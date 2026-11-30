# Exercise 5 — EASY-CHATGPT

**Code:** `week1/exercise5/` — FastAPI proxy (`app/main.py`), vanilla JS/HTML/CSS client (`app/static/`), `Dockerfile`, `docker-compose.yml` (port **6661**), `.env.example`, and a `README.md` with run instructions. `.env` is gitignored.

**What it does:**

- **Baseline:** `POST /api/chat`. FastAPI calls the LLM, waits for the whole answer and returns it.
- **Advanced:** `POST /api/chat/stream`. FastAPI opens a streamed call (`stream=True`, `stream_options.include_usage`) and relays each token to the browser as server-sent events.
- **Best (vision):** attach an image and it is sent as a base64 `data:` URI in an `image_url` content part.
- **Markdown rendering:** replies are rendered with `marked` + `DOMPurify`.
- **Context view:** shows the exact JSON body sent to the model, a usage table per call, and a bar chart of `prompt_tokens`, which climbs every turn because the browser re-sends the whole history.

## Screenshot

![EASY-CHATGPT running — chat and context view](screenshot.png)

## Which model I drove the coding agent with, and why

I used **Claude Code with Claude Opus 5.5** instead of OpenCode. The exercise says a coding agent is only as good as the model behind it, and recommends renting a strong agentic model rather than using a small local one. Exercise 3 confirmed this for me: my local `qwen3:1.7b` invented facts and broke down in Basque, so it could not drive an agent through real software work.

## One thing the agent got wrong that I caught and fixed

When I added my API key to `.env`, the agent assumed it was an **OpenAI** key and set `OPENAI_ENDPOINT=https://api.openai.com/v1`. Every message in the chat then failed with `HTTP 401 — Incorrect API key provided: sk-or-v1****…`. The masked key in the error starts with `sk-or-v1`, which is the prefix of an **OpenRouter** key. I changed `.env` to `OPENAI_ENDPOINT=https://openrouter.ai/api/v1` and `MODEL=openai/gpt-4.1-mini` and restarted the server, which only reads `.env` at startup. After that it worked. Lessons: check the agent's assumptions about configuration, and read the error message, because the proxy passes the upstream error through to the chat window.

## What I'd want it to do next

I'd want it to remember conversations across sessions (chat history in SQLite) and to call tools or search my own documents, instead of only answering from what the model already knows.
