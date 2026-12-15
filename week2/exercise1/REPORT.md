# W2-Ex1 — EASY-ASSISTANT is born

**Code:** `week2/exercise1/` (README explains how to run it). Screenshots taken from the app running with `docker compose up` → http://localhost:6662, answering through my local Ollama.
**Answering model:** `qwen3:1.7b` on my local Ollama. **Coding agent:** Claude Code (Claude Opus 5.5).
**Document:** `week2/exercise1/samples/course_notes.txt` — my own notes about this course (2,960 characters).

## The assistant I built — "Course helper"

**System prompt**
```
You are a helpful assistant for the document you are given. Answer only from that document.
If the answer is not in it, say that you do not know.
```

**Prompt template**
```
Use only the information in the context below to answer the question.
If the answer is not in the context, say that you do not know.

Context:
----
{context}
----

Question: {user_input}
```

## Answering correctly from the document

![Correct answer from the document](ex1_correct.png)

*"How many tokens did the raw Wikipedia HTML page cost compared with the clean Markdown version?"* → *"The raw Wikipedia HTML page cost 306,852 tokens, which is approximately 38 times more than the clean Markdown version."* The 306,852 comes straight from my document, and the model even computed the ratio itself (306,852 / 8,123 ≈ 37.8; the document only says "roughly forty"). 833 prompt tokens for one short question.

## Failing on a question the document does not cover

![Declining a question outside the document](ex1_fail.png)

*"Who is the president of France?"* → *"I do not know. The provided context does not mention anything about the presidency of France or any political figures."* This failure is useful because it proves the assistant answers **from the document I gave it, not from what the model memorised in training** — so when it does answer, the answer is grounded in my source, and when my source is silent it says so instead of hallucinating.

## prompt_tokens

In the screenshots: **833** and **823** prompt tokens for one-line questions. In one three-turn conversation the questions were 94 → 55 → 31 characters, but `prompt_tokens` was **833 → 898 → 951**. The questions got *shorter*, yet `prompt_tokens` went *up*: about 750 of every prompt is the whole document, re-sent each turn, plus the growing history. (A repeated call showed `cached_tokens: 823` of 824 — the server can reuse the work on an identical prefix, but the tokens are still sent and counted.)

**Why it won't scale:** a large document — a 200-page manual, or many documents — would cost its full size in tokens on *every* turn and soon not fit in the context window at all (and attention is weakest in the middle of a long context), so we must retrieve only the relevant pieces instead of pasting the whole file — that is next week's dynamic RAG.
