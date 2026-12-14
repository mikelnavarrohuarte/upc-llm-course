# W2-Ex2 — Playing with the Embeddings Explorer

**Setup:** course demo `week-02/demos/03-embeddings-explorer/`, local Ollama, `nomic-embed-text` (768 dimensions). Full terminal output of my sessions: `week2/exercise2/task1_output.txt` and `task3_output.txt`.

## Task 1 — Meaning, not words

After `/seed` I typed an off-topic recipe line and then the paraphrase *"how quick is the warehouse robot?"*. Its table:

![Task 1 table: the paraphrase lands near the robot-speed sentences, the recipe lines at the bottom](task1_table.png)

The paraphrase shares almost no words with *"The warehouse robot's top speed is 2.4 metres per second"* ("quick" ≠ "speed"), yet it is the nearest (cosine 0.865), followed by the other speed question (0.778). The two cooking sentences are at the bottom (0.390 and 0.332). The ranking follows meaning, not shared words.

## Task 2 — Two names, one geometry

Every vector has **norm = 1.0000**, and for unit-length vectors distance² = 2·(1 − cosine). So distance is just a decreasing function of cosine, and both measures must rank the sentences in the same order. Example: cosine 0.865 → √(2·0.135) = 0.520, exactly the distance shown.

## Task 3 — Trying to fool it

| Pair | Cosine | What I expected |
|---|---|---|
| *I love this film* ↔ *I hate this film* | **0.698** | far apart (opposite opinion) — ✗ they are close |
| *I love this film* ↔ *This movie was wonderful* | 0.737 | close (same opinion) — ✓ |
| *The robot is very fast* ↔ *El robot es muy rápido* (Spanish) | 0.758 | close (same meaning) — ✓ |
| *The robot is very fast* ↔ *Robota oso azkarra da* (Basque) | 0.591 | close — only partly |
| *The robot is very fast* ↔ *The robot is very **slow*** | **0.893** | far — ✗ the opposite is closer than the translation |
| *The shop is open on Sundays* ↔ *The shop is **not** open on Sundays* | **0.944** | far — ✗ almost identical |
| *The shop is not open* ↔ *The shop is closed on Sundays* | 0.946 | close — ✓ |

**Matched my expectation:** the Spanish translation of "the robot is very fast" (0.758) is much closer than an unrelated sentence like *"The cat sleeps on the sofa"* (0.470). Meaning survives a change of language.

**Surprised me:** negation and opposites. *"The shop is open on Sundays"* and *"The shop is not open on Sundays"* score **0.944**, almost the same point, although they say the opposite thing. *"very fast"* vs *"very slow"* (0.893) is closer than *"very fast"* vs its own Spanish translation (0.758). In my language, the Basque translation lands even further away (0.591), which fits Week 1's finding that Basque is poorly represented.

**What this tells me:** an embedding captures what a sentence is **about** (the topic: a shop's Sunday hours, a robot's speed, an opinion of a film), but not well **what it claims** about it (open vs. closed, fast vs. slow, love vs. hate). For RAG this is fine for *finding* the right passage, but the retrieved chunk can still say the opposite of what the user asked, so the LLM must read it and the answer must be checked.
