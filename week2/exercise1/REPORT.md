# W2-Ex1 — EASY-ASSISTANT is born

**Code:** `week2/exercise1/` (README explains how to run it; `docker compose up` → http://localhost:6662).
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

*"How many tokens did the raw Wikipedia HTML page cost compared with the clean Markdown version?"* → *"The raw Wikipedia HTML page cost 306,852 tokens, while the clean Markdown version cost 8,123 tokens… roughly forty times more expensive."* — exactly the figures in my document.

## Failing on a question the document does not cover

![Declining a question outside the document](ex1_fail.png)

*"Who is the president of France?"* → *"I do not know… the provided context does not contain any information about political figures."* This failure is useful because it proves the assistant answers **from the document I gave it, not from what the model memorised in training** — so when it does answer, the answer is grounded in my source, and when my source is silent it says so instead of hallucinating.

## prompt_tokens

| Turn | Question (chars) | prompt_tokens |
|---|---|---|
| 1 | 94 | **833** |
| 2 | 55 | **898** |
| 3 | 31 | **951** |

The questions got *shorter*, yet `prompt_tokens` went *up*: about 750 of every prompt is the whole document, re-sent each turn, plus the growing history. (A repeated call showed `cached_tokens: 823` of 824 — the server can reuse the work on an identical prefix, but the tokens are still sent and counted.)

**Why it won't scale:** a large document — a 200-page manual, or many documents — would cost its full size in tokens on *every* turn and soon not fit in the context window at all (and attention is weakest in the middle of a long context), so we must retrieve only the relevant pieces instead of pasting the whole file — that is next week's dynamic RAG.
