"""EASY-ASSISTANT — EASY-CHATGPT plus assistants with single-file RAG.

An *assistant* = a name + a system prompt + a prompt template with two gaps, {context} and
{user_input}, + one plain-text document. On every chat turn the backend fills the template:
{context} <- the WHOLE document, {user_input} <- the user's message, and sends that to the model.
No chunking, no retrieval step: static RAG, "cheating at our own solitaire".

The server stays stateless about the conversation (like the OpenAI API it wraps): the browser
keeps the BARE turns (what the user typed and saw) and re-sends them; the server rebuilds the
augmented message fresh on every call and throws it away afterwards — so the document is never
accumulated in the history, it is re-injected on each turn.

Endpoints
  GET    /api/config                 model + endpoint (no key)
  GET    /api/assistants             list assistants (without the document text)
  GET    /api/assistants/{id}        one assistant, including its document
  POST   /api/assistants             create {name, system_prompt, prompt_template, filename, document}
  DELETE /api/assistants/{id}        delete
  POST   /api/chat                   baseline: whole answer as JSON
  POST   /api/chat/stream            streaming: server-sent events
  GET    /                           the frontend

Assistants are stored in a JSON file (DATA_DIR/assistants.json). Config comes from .env.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import APIError, APIStatusError, AsyncOpenAI
from pydantic import BaseModel, Field, field_validator

load_dotenv()

ENDPOINT = os.getenv("OPENAI_ENDPOINT", "http://localhost:11434/v1")
API_KEY = os.getenv("OPENAI_API_KEY", "ollama")
MODEL = os.getenv("MODEL", "qwen3:1.7b")
DEFAULT_SYSTEM = os.getenv("SYSTEM_PROMPT", "You are a helpful assistant. Answer in Markdown when it helps.")
TIMEOUT = float(os.getenv("LLM_TIMEOUT", "300"))
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
MAX_DOC_CHARS = int(os.getenv("MAX_DOC_CHARS", "1000000"))  # ~1 MB of text

client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=TIMEOUT, max_retries=2)
app = FastAPI(title="EASY-ASSISTANT")
STATIC = Path(__file__).parent / "static"


# ---------------------------------------------------------------- assistant store (JSON file)
class Store:
    """Tiny JSON-file store. Whole file is read/written each time — fine for a handful of assistants."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            self._write([])

    def _read(self) -> list[dict[str, Any]]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, items: list[dict[str, Any]]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)  # atomic: never leaves a half-written file

    def all(self) -> list[dict[str, Any]]:
        with self.lock:
            return self._read()

    def get(self, aid: str) -> dict[str, Any]:
        for a in self.all():
            if a["id"] == aid:
                return a
        raise HTTPException(404, f"assistant {aid} not found")

    def add(self, item: dict[str, Any]) -> None:
        with self.lock:
            self._write(self._read() + [item])

    def delete(self, aid: str) -> None:
        with self.lock:
            items = self._read()
            kept = [a for a in items if a["id"] != aid]
            if len(kept) == len(items):
                raise HTTPException(404, f"assistant {aid} not found")
            self._write(kept)


store = Store(DATA_DIR / "assistants.json")

PLACEHOLDER = re.compile(r"\{(context|user_input)\}")


def fill_template(template: str, context: str, user_input: str) -> str:
    """Fill both gaps in ONE pass, so braces inside the document or the question are never
    re-interpreted (str.format would crash on a document containing '{', and two sequential
    .replace() calls would substitute a '{user_input}' that happens to appear in the document)."""
    values = {"context": context, "user_input": user_input}
    return PLACEHOLDER.sub(lambda m: values[m.group(1)], template)


class AssistantIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    system_prompt: str = Field(min_length=1, max_length=10_000)
    prompt_template: str = Field(min_length=1, max_length=10_000)
    filename: str = Field(min_length=1, max_length=200)
    document: str = Field(min_length=1, max_length=MAX_DOC_CHARS)

    @field_validator("prompt_template")
    @classmethod
    def has_both_gaps(cls, v: str) -> str:
        missing = [g for g in ("{context}", "{user_input}") if g not in v]
        if missing:
            raise ValueError(f"prompt template must contain {' and '.join(missing)}")
        return v


def public(a: dict[str, Any]) -> dict[str, Any]:
    """Assistant without the (possibly large) document text."""
    return {k: v for k, v in a.items() if k != "document"}


@app.get("/api/assistants")
async def list_assistants() -> list[dict[str, Any]]:
    return [public(a) for a in store.all()]


@app.get("/api/assistants/{aid}")
async def get_assistant(aid: str) -> dict[str, Any]:
    return store.get(aid)


@app.post("/api/assistants", status_code=201)
async def create_assistant(body: AssistantIn) -> dict[str, Any]:
    item = {
        "id": uuid.uuid4().hex[:8],
        "created": int(time.time()),
        **body.model_dump(),
        "document_chars": len(body.document),
    }
    store.add(item)
    return public(item)


@app.delete("/api/assistants/{aid}", status_code=204, response_class=Response)
async def delete_assistant(aid: str) -> Response:
    store.delete(aid)
    return Response(status_code=204)  # 204 = success, no body


# ---------------------------------------------------------------- chat (the RAG happens here)
class ChatRequest(BaseModel):
    assistant_id: str | None = None  # None = plain EASY-CHATGPT behaviour, no document
    # BARE turns as the user saw them. Last one must be the new user message. Content is a string,
    # or a list of parts for vision: [{"type":"text",...}, {"type":"image_url",...}]
    messages: list[dict[str, Any]] = Field(min_length=1)
    temperature: float = Field(0.7, ge=0.0, le=2.0)


def augment(content: Any, template: str, document: str) -> Any:
    """Put the filled template where the user's text was (keeps any image parts untouched)."""
    if isinstance(content, str):
        return fill_template(template, document, content)
    parts = []
    for p in content:
        if p.get("type") == "text":
            p = {**p, "text": fill_template(template, document, p.get("text", ""))}
        parts.append(p)
    return parts


def build_payload(req: ChatRequest) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Build the exact body sent to the LLM. Returns (payload, rag_info for the context view)."""
    turns = [m for m in req.messages if m.get("role") in ("user", "assistant")]
    if not turns or turns[-1]["role"] != "user":
        raise HTTPException(422, "the last message must be the user's new message")
    rag = None
    if req.assistant_id:
        a = store.get(req.assistant_id)
        system = a["system_prompt"]
        last = {"role": "user", "content": augment(turns[-1]["content"], a["prompt_template"], a["document"])}
        turns = turns[:-1] + [last]  # only THIS turn is augmented; history stays bare
        rag = {"assistant": a["name"], "filename": a["filename"], "document_chars": len(a["document"]),
               "filled_prompt": last["content"] if isinstance(last["content"], str)
               else next((p["text"] for p in last["content"] if p.get("type") == "text"), "")}
    else:
        system = DEFAULT_SYSTEM
    payload = {"model": MODEL, "messages": [{"role": "system", "content": system}, *turns],
               "temperature": req.temperature}
    return payload, rag


def reasoning_of(obj: Any) -> str:
    """Thinking models put their trace in a non-standard field: `reasoning` (Ollama) or
    `reasoning_content` (DeepSeek, vLLM). The openai SDK keeps unknown fields as extras."""
    extra = getattr(obj, "model_extra", None) or {}
    return extra.get("reasoning") or extra.get("reasoning_content") or ""


def error_detail(e: Exception) -> str:
    if isinstance(e, APIStatusError):
        return f"LLM returned HTTP {e.status_code}: {e.message}"
    return f"Could not reach the LLM at {ENDPOINT}: {e}"


@app.get("/api/config")
async def config() -> dict[str, str]:
    return {"model": MODEL, "endpoint": ENDPOINT}


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    """Baseline: forward, wait for the whole answer, return it."""
    payload, rag = build_payload(req)
    try:
        resp = await client.chat.completions.create(**payload)
    except APIError as e:
        raise HTTPException(502, error_detail(e)) from e
    choice = resp.choices[0]
    return {
        "request": payload,
        "rag": rag,
        "content": choice.message.content or "",
        "reasoning": reasoning_of(choice.message),
        "finish_reason": choice.finish_reason,
        "model": resp.model,
        "usage": resp.usage.model_dump() if resp.usage else None,
    }


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """Streaming: relay the LLM's chunks as SSE. Events: request, rag -> (reasoning|delta)* -> usage? -> done|error."""
    payload, rag = build_payload(req)  # raises 404/422 before the stream starts

    async def relay():
        yield sse("request", payload)
        yield sse("rag", rag)
        finish_reason = None
        try:
            stream = await client.chat.completions.create(
                **payload, stream=True, stream_options={"include_usage": True})
            async for chunk in stream:
                if chunk.choices:
                    c = chunk.choices[0]
                    if r := reasoning_of(c.delta):
                        yield sse("reasoning", r)
                    if c.delta.content:
                        yield sse("delta", c.delta.content)
                    finish_reason = c.finish_reason or finish_reason
                if chunk.usage:
                    yield sse("usage", chunk.usage.model_dump())
            yield sse("done", {"finish_reason": finish_reason, "model": MODEL})
        except APIError as e:
            yield sse("error", error_detail(e))

    return StreamingResponse(relay(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
