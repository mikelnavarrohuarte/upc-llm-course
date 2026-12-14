# W2-Ex3 — Collections, ingestion, and the retrieval gate

**Setup:** course demos `04-collections-explorer`, `simple-dynamic-rag` and `05-embeddings-rag-explorer`, all on local Ollama (`nomic-embed-text` for embeddings, `qwen3:1.7b` for answers). Raw terminal output of every run is in `week2/exercise3/` (`task1_run1.txt`, `task1_run2.txt`, `task2_ingest.txt`, `task2_chat.txt`, `task3_pass1.txt`, `task3_pass2.txt`).

## Task 1 — A collection is a database

I `/add`-ed four chunks about the Basque language (source `euskara-notes`), quit, and started again. **The four chunks and their embeddings were still there, with their metadata (source and chunk number 0–3).** They live on disk in `collections-store/`: a ChromaDB database made of `chroma.sqlite3` (the texts and metadata) and a folder of binary files (`data_level0.bin`, `link_lists.bin`, …) holding the vector index. Queries with words my chunks never use still found the right one: *"Which tongue has no relatives at all?"* → the "language isolate" chunk (0.618); *"how do words get longer?"* → the "agglutinative" chunk (0.533).

## Task 2 — Ingesting a real document two ways

**Document:** my Week 1 lecture PDF *"The LLM as a Software Component"* (`lecture-2.pdf`, 16 pages → 35,788 characters of Markdown). Note: the demo could not read PDFs out of the box, because its `pyproject.toml` installs `markitdown` without the `[pdf]` extra. I added `markitdown[pdf]` to the demo's environment.

| Strategy | Chunks | Chunk sizes |
|---|---|---|
| `chars` (800, overlap 100) | **52** | ~800 chars each |
| `sections` (cut at `##`) | **4** | 22,809 · 48 · 91 · 12,832 chars |

Same three questions to both collections:

| Question | `bychars` | `bysections` |
|---|---|---|
| Why does Spanish/Catalan cost more than English? | ✅ correct (tokenizer trained mostly on English; 27 vs 18 tokens). Top chunk **0.77** | ❌ answered *"MIXED"* — it followed a sentiment-classification example prompt inside the lecture text |
| Difference between SFT and RLHF? | ✅ imitation vs. preferences, as in the lecture. Top **0.79** | ⚠️ generic answer, not from the lecture. Top 0.46 |
| What does temperature do? | ✅ correct (low = greedy, high = more diverse). Top 0.58 | ❌ partly wrong ("low temperature (e.g., 0.7)"). Top 0.48 |
| prompt_tokens | 956 – 1,145 (4 of 52 chunks) | **2,050 every time** |

**`chars` retrieved much better for this document.** MarkItDown turns a PDF into plain text with **no real Markdown headings**: the lecture's sections ("1 · From architecture to interface") became normal lines. The only `##` it contained were an *example prompt* inside the lecture (`## Role`, `## Instruction`, `## Review`). So `sections` produced 2 giant chunks and 2 tiny ones. A giant chunk is "about everything", so its similarity is low for every question (0.40–0.49). It was also far too big for the model. `prompt_tokens` stayed at exactly 2,050 although the 4 chunks are ~9,000 tokens, which means **Ollama silently truncated the prompt to fit qwen3's context window**, and most of the document never reached the model. The `sections` strategy only works when the converted document really has headings, as Markdown or a well-tagged DOCX does.

## Task 3 — The threshold band

`embeddings-rag-explorer` pointed at (a copy of) my `bychars` collection. The demo also adds its own 15 `knowledge.txt` chunks about Acme Robotics, so the collection had 67 chunks.

| Question | Best similarity | thr 0.40 | thr 0.50 | thr 0.60 | thr 0.80 |
|---|---|---|---|---|---|
| Off-topic: "Give me a recipe for noodles." | 0.474 | injected | **✗ nothing** | ✗ | ✗ |
| Off-topic: "Who won the 2010 football World Cup?" | 0.452 | injected | **✗ nothing** | ✗ | ✗ |
| Real: "What does the temperature parameter do?" | 0.582 | ✓ | ✓ (2 chunks) | **✗ starves** | ✗ |
| Real: "Difference between SFT and RLHF?" | 0.794 | ✓ | ✓ | ✓ | **✗ starves** |

**The band I found: about 0.48 – 0.58. I would set the threshold at 0.50.** At 0.50 both off-topic questions inject nothing, and both real questions still get their chunks. At 0.60 the temperature question already starves. At the default 0.40 the noodle question injected 4 junk chunks; the grounded system prompt was the second line of defence, and the model still answered *"The provided context does not contain any information about a recipe for noodles"*. Even at 0.50 one irrelevant Acme chunk (0.521) slipped into the temperature answer, so the gate filters but does not guarantee relevance.

**Why it can't be hard-coded:** the similarity scores depend on the embeddings model (another model has a different scale and spread), on the document (its topic and how it is chunked: my big `sections` chunks scored 0.40–0.49 even for good questions), and on the kinds of questions users ask. So the threshold has to be calibrated for each model, corpus and application, and re-checked when any of them changes.
