# EASY-ASSISTANT

EASY-CHATGPT (week 1) grown into a **single-file RAG** app. You create **assistants**, each with a
name, a system prompt, a prompt template and one plain-text document. On every chat turn the
backend fills the template — `{context}` ← the **whole document**, `{user_input}` ← your message —
and sends it to the model. The model answers from your document, not from its training.

```
browser ──bare turns──▶ FastAPI ──system prompt + history + FILLED TEMPLATE──▶ LLM (Ollama / cloud)
   ▲  keeps only what       │  builds the augmented message fresh every call,
   └── the user saw ◀───────┘  sends it, and throws it away (stateless)
```

## Features

- **Assistants**: create (`+ New assistant`), select, delete. Stored in `data/assistants.json` (JSON file, no database).
- **Prompt template** with `{context}` and `{user_input}` gaps. The server rejects a template missing either gap. Gaps are filled in one pass, so braces inside your document are never misread.
- **Upload** one `.txt`/`.md` document per assistant (read as UTF-8 in the browser, max ~1 MB of text).
- **Context view**: the assistant's system prompt and template, the **filled prompt actually sent this turn**, the full request JSON, and a usage table + bar chart of `prompt_tokens` per call — you can watch the whole file ride along on every turn.
- Everything from EASY-CHATGPT still works: baseline / **streaming** (SSE) / **vision**, Markdown rendering, thinking traces. Choose "— none —" for plain chat.
- The browser keeps only the **bare** turns (what you typed and saw). The document is re-injected on each call, never accumulated in the history — the design from Lecture 2.2 (*"what happens in Vegas stays in Vegas"*).

## Run it with Docker

```bash
cp .env.example .env          # then edit: OPENAI_ENDPOINT, OPENAI_API_KEY, MODEL
docker compose up --build     # -> http://localhost:6662
```

Assistants are saved in `./data/` on the host (mounted into the container), so they survive restarts.

**Local model (Ollama, no key, no cost)** — the default in `.env.example`:

```
OPENAI_ENDPOINT=http://host.docker.internal:11434/v1
OPENAI_API_KEY=ollama
MODEL=qwen3:1.7b
```

On Linux and WSL, Ollama only listens on `127.0.0.1` by default, so the container **cannot reach it** and every
message fails with:

```
⚠️ Could not reach the LLM at http://host.docker.internal:11434/v1: Connection error.
```

Make Ollama listen on all interfaces (one time, needs `sudo`):

```bash
sudo mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_HOST=0.0.0.0"\n' | sudo tee /etc/systemd/system/ollama.service.d/override.conf
sudo systemctl daemon-reload && sudo systemctl restart ollama
ss -ltn | grep 11434        # must show *:11434 or 0.0.0.0:11434, not 127.0.0.1:11434
```

No need to restart the container; just send the message again. (If Ollama is not a systemd service, start it
with `OLLAMA_HOST=0.0.0.0 ollama serve`. Docker Desktop on macOS/Windows needs none of this.) To undo it, delete
`override.conf` and restart Ollama.

**Cloud model**: put e.g. `https://openrouter.ai/api/v1`, your key and `openai/gpt-4.1-mini` in `.env`. Same code.

## Run it without Docker

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # set OPENAI_ENDPOINT=http://localhost:11434/v1
.venv/bin/uvicorn app.main:app --port 6662 --reload
```

## Try it

A sample document is in [`samples/course_notes.txt`](samples/course_notes.txt). Create an assistant with it
(the default system prompt and template are pre-filled), then:

1. ask something the document answers — *"How many tokens did the raw HTML page cost compared with the Markdown?"*;
2. ask something it does not — *"Who is the president of France?"* → it should say it does not know;
3. watch `prompt_tokens` in the context view: it stays large (and grows) even when your questions get shorter.

## Files

```
app/main.py           FastAPI: assistant store (JSON) + RAG chat (/api/chat, /api/chat/stream)
app/static/index.html chat, assistant picker, "new assistant" dialog, context view
app/static/app.js     client: bare-turn history, SSE parsing, Markdown, assistant management
app/static/style.css  layout (light/dark)
samples/              a test document
Dockerfile, docker-compose.yml, .env.example
```

## API

| Method | Path | Body / result |
|---|---|---|
| GET | `/api/assistants` | list (without document text) |
| GET | `/api/assistants/{id}` | one assistant, with document |
| POST | `/api/assistants` | `{name, system_prompt, prompt_template, filename, document}` → 201 |
| DELETE | `/api/assistants/{id}` | 204 |
| POST | `/api/chat` | `{assistant_id, messages, temperature}` → answer + `request` + `rag.filled_prompt` + `usage` |
| POST | `/api/chat/stream` | same, as server-sent events: `request`, `rag`, `reasoning`*, `delta`*, `usage`, `done` / `error` |
