# EASY-CHATGPT

A small chatbot server: a **FastAPI proxy** between a **vanilla JS/HTML/CSS** chat page and any
**OpenAI-compatible LLM** (Ollama on your laptop, OpenRouter, OpenAI…). The browser never calls the
model directly.

```
browser (index.html + app.js)  ──POST /api/chat or /api/chat/stream──▶  FastAPI (app/main.py)
        ▲  JSON or server-sent events                                     │  POST {OPENAI_ENDPOINT}/chat/completions
        └─────────────────────────────────────────────────────────────────┘◀─ LLM (Ollama / cloud)
```

## Features

| Version | What it does | Where |
|---|---|---|
| **Baseline** | No streaming: FastAPI waits for the whole answer and returns it as JSON. Untick **streaming** in the header. | `POST /api/chat` |
| **Advanced** | Streaming: FastAPI opens a streamed call to the LLM and relays each token to the browser as **server-sent events**, so the answer types out live. Default mode. | `POST /api/chat/stream` |
| **Best** | Vision: attach an image (📎) and it is sent with your question as a base64 `data:` URI in an `image_url` content part. Needs a vision-capable model (e.g. `gemma3:4b` on Ollama). A text-only model returns a clear error. | same endpoints |

- **Markdown rendering** of replies (code blocks, lists, tables, headings) with `marked` + `DOMPurify` (sanitised; no framework).
- **Context view** (right panel): the exact JSON body sent to the model on the last call, plus a token-usage table and a bar chart of `prompt_tokens` per call. You can see the conversation grow and the input tokens climb, because the whole history is re-sent every turn.
- **Thinking models**: if the model returns a reasoning trace (`reasoning` / `reasoning_content`, e.g. Qwen3, DeepSeek), it is shown in a collapsible "thinking…" box.
- **Stateless server**: the browser owns the `messages` list. "New chat" simply empties it.
- Upstream errors (model down, wrong model name, image to a text-only model) come back as readable messages, not crashes.

## Run it with Docker (the normal way)

1. Copy the config and edit it:
   ```bash
   cp .env.example .env
   ```
   `.env` holds `OPENAI_ENDPOINT`, `OPENAI_API_KEY` and `MODEL`. It is gitignored: never commit it.
2. Start it:
   ```bash
   docker compose up --build
   ```
3. Open **http://localhost:6661**.

### Using Ollama on the same machine

Inside the container, `localhost` is the container itself, so `.env.example` points at
`http://host.docker.internal:11434/v1` (the compose file maps that name to the host).

On Linux and WSL, Ollama only listens on `127.0.0.1` by default, so the container **cannot reach it** and every
message fails with `⚠️ Could not reach the LLM at http://host.docker.internal:11434/v1: Connection error.`
Make Ollama listen on all interfaces (one time, needs `sudo`):

```bash
sudo mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_HOST=0.0.0.0"\n' | sudo tee /etc/systemd/system/ollama.service.d/override.conf
sudo systemctl daemon-reload && sudo systemctl restart ollama
ss -ltn | grep 11434          # must show *:11434 or 0.0.0.0:11434, not 127.0.0.1:11434

ollama pull qwen3:1.7b        # text, small
ollama pull gemma3:4b         # vision-capable, for image attachments
```

If Ollama is not a systemd service, start it with `OLLAMA_HOST=0.0.0.0 ollama serve` instead. To undo it, delete
`override.conf` and restart Ollama.

Docker Desktop on macOS/Windows reaches the host Ollama with no extra setup.

### Using a cloud provider

Set the three variables in `.env`, for example for OpenRouter:

```
OPENAI_ENDPOINT=https://openrouter.ai/api/v1
OPENAI_API_KEY=sk-or-...
MODEL=openai/gpt-4.1-mini
```

Same code; only `.env` changes.

## Run it without Docker (development)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # then set OPENAI_ENDPOINT=http://localhost:11434/v1
.venv/bin/uvicorn app.main:app --port 6661 --reload
```

## Files

```
app/main.py           FastAPI proxy: /api/config, /api/chat (baseline), /api/chat/stream (SSE)
app/static/index.html chat page + context view
app/static/app.js     client: keeps the conversation, calls the server, parses SSE, renders Markdown
app/static/style.css  layout (light/dark, works on narrow screens)
Dockerfile            python:3.12-slim + uvicorn on port 6661
docker-compose.yml    builds the image, reads .env, maps 6661:6661, adds host.docker.internal
.env.example          config template (copy to .env)
```

## Notes

- An attached image stays in the conversation and is **re-sent on every later turn**, like the rest of the history. Images cost many tokens, so watch `prompt_tokens` jump in the context view.
- Optional variables: `SYSTEM_PROMPT` (default: a short helpful-assistant prompt) and `LLM_TIMEOUT` (seconds, default 300).
