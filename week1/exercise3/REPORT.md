# Exercise 3 — Run a model on your own machine

**Setup:** Ollama 0.40.19 on my laptop (WSL2 Ubuntu, 8 CPU cores, ~7 GB RAM, no GPU).
**Model:** `qwen3:1.7b` (1.4 GB at 4-bit). The suggested `ministral-3:14b` (~9 GB) and `ministral-3:8b` (~6 GB) do not fit in 7 GB of RAM alongside the OS. Following the guide's rule (0.5–0.7 GB per billion parameters; 8 GB → up to ~8B, and in practice less), a ~2B model is the safe choice. It is also the same model as Exercise 2, now served by Ollama.
**How:** I talked to the model through Ollama. To keep every answer, the prompts are scripted in `week1/exercise3/experiments.py`, which calls Ollama's local `/api/chat` and is equivalent to typing them into `ollama run qwen3:1.7b`. The full transcript is in `week1/exercise3/transcript_qwen3_1.7b.md`. Each try is a fresh conversation unless stated otherwise. Thinking mode was off except in one test.

## What I tried, and what happened

| # | Direction | Result |
|---|---|---|
| 1 | Plain task, no examples: make *"send me the files now, you're late again"* polite | ✅ / ⚠️ *"Please send me the files now. I appreciate your promptness."* It did the task with no examples, but it kept the blunt "now" and quietly dropped the "late again" part. |
| 2 | Made-up rule from examples: `blorp(3)=7, blorp(5)=11, blorp(10)=21, blorp(8)=?` | ✅ **17** (correct, rule 2n+1). But it wrote **1,121 tokens** (52 s) of algebra (fitting a quadratic) for a one-line answer. |
| 3 | Strict format: names and ages as a JSON array only, "no other text" | ✅ Perfect, parsable JSON for Ane 34, Jon 29, Miren 81, with no extra text. |
| 4 | Another language: **Basque** ("Euskaraz erantzun: zer da hizkuntza-eredu handi bat? Bi esalditan.") | ❌ **Complete failure.** 375 tokens of meaningless, looping text: it repeats "Euskaraz ez da hizkuntza-eredu handi bat… ezein izan da hizkuntza-eredu handi bat" over and over. It looks like Basque, but it is not grammatical and says nothing. |
| 5 | Another language: **Spanish**, same question | ✅ Two correct, if shallow, sentences (43 tokens, 2 s). |
| 6 | Small piece of code: `is_palindrome(s)` with 3 asserts | ✅ Correct and idiomatic (lowercase, `isalnum` filter, `s == s[::-1]`). The three asserts pass. |
| 7 | Tokenization trap: how many r's in "strawberry"? | ✅ **3**. Correct, even though (Exercise 1) the word is a single token. Modern models are trained around this classic gotcha (Lecture 2, §3). |
| 8 | Confidently wrong: summarise a paper I invented (*"Recursive Gradient Folding for Sparse Transformers"*, Marquart & Lindqvist, NeurIPS 2019) | ❌ **Fabricated** three fluent, technical bullet points ("aggregates gradients across layers… improved convergence…") about a paper that does not exist. There was no hedging and no "I don't know this paper". |
| 9 | Confidently wrong: who was mayor of Pamplona in 1987? | ❌ *"The mayor of Pamplona in 1987 was José María Azorín."* Stated as a fact. As far as I can verify, nobody of that name was mayor: in 1987 the post went from Julián Balduz to Javier Chourraut. The name sounds plausibly Spanish, and that is all. |
| 10 | Arithmetic: 3 × 2.50 + 2 × 1.20, minus 15 %, "answer with only the amount" | ⚠️ It **ignored "only the amount"** and reasoned step by step anyway. The maths was right (8.415), but it rounded the final answer **wrong: $8.41** instead of $8.42. |
| 11 | Same arithmetic, **thinking mode on** | ✅ **$8.42**, correct. But it took **3,640 tokens and 265 s**, against 163 tokens and 7 s without thinking: about 22× the output tokens and 39× the time. |
| 12 | Same question three times, fresh conversations: *"Invent a name for a coffee shop in Bilbao. Just the name."* | Different results: **"Esperanza"**, **"Café Lume"**, **"Café Lume"**. The output is non-deterministic because sampling is stochastic. |
| 13 | One conversation, three turns: told it my name and the number 42, asked for a haiku, then asked it to recall both | ✅ It recalled "Mikel" and "42", because the whole history is re-sent each turn. The haiku was not 5-7-5, though (5/4/3 syllables). |
| 14 | The same recall question in a **new** conversation | ❌ *"I don't have a name, but I was asked to remember the number **13**."* It has no memory, and instead of saying so it **invented** a number. |

## What the model could do

A 1.4 GB model running offline on a laptop CPU, with no GPU, could do a lot:
- follow plain-language instructions with no examples (instruction following);
- infer a made-up rule from three examples (in-context / few-shot learning);
- emit exactly the JSON structure I asked for (format following);
- write correct small Python functions;
- solve multi-step arithmetic;
- answer in Spanish;
- keep track of a multi-turn conversation.

These are the emergent abilities from Lecture 2, §5, at a size I can run myself.

## What surprised me

- **Basque collapsed completely, but Spanish was fine.** I expected weaker Basque, not degenerate repetition. It connects directly to Exercise 1: Basque is rare in training data (+92 % token penalty), so a small model has seen too little of it. Once it starts repeating, every repeated phrase becomes part of its own input and makes the next repetition more likely (Lecture 1, §4). For my language, a small local model is not usable.
- **Thinking is very expensive.** Turning on thinking fixed a rounding error, but it cost 22× the output tokens and 39× the time (4.5 minutes on CPU). Output is the serial, slow half of a call (Lecture 2, §7), and on a laptop you feel it.
- **The model "thinks out loud" even when told not to.** For the arithmetic I asked for only the amount, and it still wrote out its working. With thinking off it still reasons visibly, because it was fine-tuned to reason by default. For blorp it spent 1,121 tokens on a problem worth 5.
- **It remembered the conversation within one session, and nothing across sessions.** Seeing the "13" answer in a new conversation made it concrete that the memory lives in the message list the client re-sends, not in the model (Lecture 3, §3).

## Where it failed or was confidently wrong

1. **Invented paper (#8):** a fully fabricated, authoritative summary. This is the classic hallucination from Lecture 2, §7: plausibility, not truth.
2. **Invented mayor (#9):** a specific local fact, delivered in one confident sentence, with a made-up name. Knowledge about small or local topics is thin in a 1.7B model, and it fills gaps instead of saying "I don't know".
3. **Invented memory (#14):** asked about a previous conversation, it made up the number 13 instead of saying it has no memory.
4. **Basque (#4):** fluent-looking but meaningless output.
5. **Smaller slips:** wrong rounding ($8.41), a haiku that isn't 5-7-5, and a "polite" rewrite that dropped part of the meaning.

**Does starting a new conversation change the results?** Yes, in two ways. (a) Within one conversation, earlier turns are part of the input, so the model can refer back to them; in a new conversation they are gone. (b) The same prompt in fresh conversations can give different answers (#12), because sampling is random. The lesson I take: never trust, always verify. A model this size needs validation around it, and anything that requires current or local facts must be provided in the prompt.
