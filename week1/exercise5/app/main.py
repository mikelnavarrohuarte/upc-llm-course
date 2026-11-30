"""EASY-CHATGPT — a FastAPI proxy between a vanilla-JS chat client and any OpenAI-compatible LLM.

The browser never talks to the model. It sends the whole conversation (the `messages` list) to this
server; the server forwards it to the LLM over the Chat Completions API and relays the answer back.
The server is stateless, like the LLM API itself: the client owns the context list and re-sends it.

Endpoints
  GET  /api/config        model name + endpoint (no key) for the UI header
  POST /api/chat          baseline: wait for the full answer, return it as JSON
  POST /api/chat/stream   advanced: relay the LLM's token stream as server-sent events (SSE)
  GET  /                  the static frontend

Config comes only from environment variables (.env): OPENAI_ENDPOINT, OPENAI_API_KEY, MODEL.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import APIError, APIStatusError, AsyncOpenAI
from pydantic import BaseModel, Field

load_dotenv()

ENDPOINT = os.getenv("OPENAI_ENDPOINT", "http://localhost:11434/v1")
API_KEY = os.getenv("OPENAI_API_KEY", "ollama")
MODEL = os.getenv("MODEL", "qwen3:1.7b")
SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "You are a helpful assistant. Answer in Markdown when it helps.")
TIMEOUT = float(os.getenv("LLM_TIMEOUT", "300"))

client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=TIMEOUT, max_retries=2)
app = FastAPI(title="EASY-CHATGPT")
STATIC = Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    # Each message is {role, content}; content is a string, or a list of parts for vision:
    # [{"type": "text", "text": ...}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}]
    messages: list[dict[str, Any]] = Field(min_length=1)
    temperature: float = Field(0.7, ge=0.0, le=2.0)


def build_payload(req: ChatRequest) -> dict[str, Any]:
    """The exact body sent to the LLM: system prompt first, then the client's conversation."""
    messages = [m for m in req.messages if m.get("role") in ("user", "assistant")]
    return {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *messages],
        "temperature": req.temperature,
    }


def reasoning_of(obj: Any) -> str:
    """Thinking models return their trace in a non-standard field: `reasoning` (Ollama) or
    `reasoning_content` (DeepSeek, vLLM). The openai SDK keeps unknown fields as extras."""
    extra = getattr(obj, "model_extra", None) or {}
    return extra.get("reasoning") or extra.get("reasoning_content") or ""


def error_detail(e: Exception) -> str:
    if isinstance(e, APIStatusError):
        return f"LLM returned HTTP {e.status_code}: {e.message}"
    return f"Could not reach the LLM at {ENDPOINT}: {e}"


@app.get("/api/config")
async def config() -> dict[str, str]:
    return {"model": MODEL, "endpoint": ENDPOINT, "system_prompt": SYSTEM_PROMPT}


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict[str, Any]:
    """Baseline (no streaming): forward, wait for the whole answer, return it in one piece."""
    payload = build_payload(req)
    try:
        resp = await client.chat.completions.create(**payload)
    except APIError as e:
        raise HTTPException(status_code=502, detail=error_detail(e)) from e
    choice = resp.choices[0]
    return {
        "request": payload,  # what was actually sent — shown in the context view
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
    """Advanced (streaming): open a streamed call to the LLM and relay each chunk to the browser
    as it arrives. Events: request -> (reasoning | delta)* -> usage? -> done | error."""
    payload = build_payload(req)

    async def relay():
        yield sse("request", payload)
        finish_reason = None
        try:
            stream = await client.chat.completions.create(
                **payload, stream=True, stream_options={"include_usage": True}
            )
            async for chunk in stream:
                if chunk.choices:
                    c = chunk.choices[0]
                    if r := reasoning_of(c.delta):
                        yield sse("reasoning", r)
                    if c.delta.content:
                        yield sse("delta", c.delta.content)
                    finish_reason = c.finish_reason or finish_reason
                if chunk.usage:  # arrives on the final chunk thanks to include_usage
                    yield sse("usage", chunk.usage.model_dump())
            yield sse("done", {"finish_reason": finish_reason, "model": MODEL})
        except APIError as e:
            yield sse("error", error_detail(e))

    return StreamingResponse(
        relay(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
