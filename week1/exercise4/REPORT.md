# Exercise 4 — Call the LLM from code

**Model:** `qwen3:1.7b` served by my local Ollama (0.40.19), the same model as Exercises 2 and 3.
**Machine:** laptop, Windows + WSL2 Ubuntu, 8 CPU cores, ~7 GB RAM, no GPU. `ministral-3:8b` (~6 GB) does not fit alongside the OS, so I set `MODEL=qwen3:1.7b`, one of the options the exercise suggests.
**Code:** `week1/exercise4/call.py` and `call.sh` (course files, unchanged), plus my `temperature.py` (the same call repeated at several temperatures). Config is in `.env`, copied from `.env.example`. It is not committed, because `.env` is in `.gitignore`.

```
OPENAI_ENDPOINT=http://localhost:11434/v1
OPENAI_API_KEY=ollama
MODEL=qwen3:1.7b
```

## Output of `python call.py` (openai SDK)

```
Hello, how can I assist you today?
---
usage        : CompletionUsage(completion_tokens=123, prompt_tokens=27, total_tokens=150, completion_tokens_details=None, prompt_tokens_details=PromptTokensDetails(audio_tokens=None, cache_write_tokens=None, cached_tokens=26, image_tokens=None, text_tokens=None))
finish_reason: stop
```

## Output of `bash call.sh` (raw curl)

```json
{"id":"chatcmpl-732","object":"chat.completion","created":1796050281,"model":"qwen3:1.7b","system_fingerprint":"fp_ollama",
 "choices":[{"index":0,"message":{"role":"assistant","content":"Hello, welcome to the chat.",
   "reasoning":"Okay, the user wants me to say hello in one sentence. Let me think. They probably want a simple, concise response. Maybe start with \"Hello, \" then a sentence. But since it's one sentence, I need to make sure it's complete. Maybe \"Hello, welcome to the chat.\" That's friendly and straightforward. Or \"Hello, how can I assist you?\" But the first one is shorter. Yeah, \"Hello, welcome to the chat.\" That works. Let me check if it's within the character limit. It's 13 words, seems okay. Alright, that's the response.\n"},
   "finish_reason":"stop"}],
 "usage":{"prompt_tokens":27,"prompt_tokens_details":{"cached_tokens":1},"completion_tokens":138,"total_tokens":165}}
```

**Reading the usage block:**
- **Prompt:** 27 tokens (the system message, the user message and the chat-template tokens).
- **Completion:** 123–138 tokens for a five-word answer. Qwen3 is a thinking model: the raw JSON shows a `reasoning` field next to `content`, and those reasoning tokens are counted as completion tokens. On a paid API I would be billed for about 25× more output than the visible answer. In its reasoning the model also claims the five-word answer is "13 words", a small, confident error inside the hidden part of the response.
- **Cached tokens:** in the second call, 26 of the 27 prompt tokens were `cached_tokens`. Ollama reused the work it had done on the identical prefix from the previous call. This is the prefix caching from Lecture 2, §7: the input is processed as a block, so a fixed prefix can be computed once and reused.
- **`finish_reason: stop`:** the model ended on its own and did not hit the token limit (that would be `length`).
- Both outputs are the **same JSON response**. `call.py` reads it through typed objects (`resp.choices[0].message.content`); `call.sh` prints it raw.

## What changed when I changed the temperature

Same call, 5 runs at each temperature (`temperature.py`; output in `temperature_qwen3_1.7b.txt`):

| temperature | Visible answers (5 runs) | completion_tokens |
|---|---|---|
| **0.0** | `Hello, how can I assist you today?` ×5, identical | 141, 141, 141, 141, 141 |
| **1.5** | `…assist you today?` ×4, `Hello, how can I help you today?` ×1 | 114, 134, 139, 154, 101 |

- **At 0.0**, decoding is greedy (it always picks the most probable token). The five runs were bit-for-bit identical, including the hidden reasoning (exactly 141 tokens every time).
- **At 1.5**, sampling spreads probability over less likely tokens. The visible greeting barely changed (one run said "help" instead of "assist"), but the **hidden reasoning was different every run** (101 to 154 tokens), so the cost changed from call to call. With such a short, constrained task ("terse", "one sentence") there is little room for variety in the answer itself. In Exercise 3, an open task (inventing a café name) varied much more.
- Earlier runs at the default **0.7** also varied: "Hello, welcome to the chat." vs. "Hello, how can I assist you today?".
- Takeaway: temperature is the dial on randomness (Lecture 2, §8). Use 0 for repeatable pipelines and tests; on the same machine and model it was fully repeatable. Use higher values for creative variety, at the price of unpredictable output and unpredictable token cost.

## Changing the model in `.env`

I tried to add a second local model (`ministral-3:3b`, and later `gemma3:4b`) with `ollama pull`, but neither download finished on my connection. So `qwen3:1.7b` is the only model I ran `call.py` against in this exercise. The model swap is still demonstrated in Exercise 5, where the same OpenAI-format client code runs against my local Ollama (`qwen3:1.7b`) and against a cloud model through OpenRouter (`openai/gpt-4.1-mini`). The only thing that changes between them is the three lines in `.env`.

## Why the same code reached a different model

`call.py` and `call.sh` never mention a provider. They send a standard OpenAI-format Chat Completions request (`POST {OPENAI_ENDPOINT}/chat/completions` with `model` and `messages`), and every compatible server (OpenAI, OpenRouter, Groq, or Ollama on my laptop) speaks that same wire format. So **only the configuration in `.env` (endpoint, key, model name) decides which model answers, not the code**. I did not have an OpenAI key, and `responses_openai.py` is not in the current course repository, so I did not run it. That script uses `/v1/responses`, which is OpenAI-only, and it would fail on Ollama for exactly that reason: the portable contract is `/v1/chat/completions`.
