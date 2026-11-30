# Exercise 1 — Tokenize, locally

**Code:** `week1/exercise1/ex_01_tokenise.py` (course script; only `PARAGRAPH_MINE` changed to Basque) and `week1/exercise1/inspect_tokens.py` (my helper that prints the actual token splits behind each count).
**Tokenizers:** `TOKENIZER_A = gpt2` (byte-level BPE, 2019) and `TOKENIZER_B = bert-base-uncased` (WordPiece, 2018).
**Run on:** laptop, WSL2 Ubuntu, CPU only — tokenizers only, no model weights.

## 1. Token count for the demo sentence

`"The model never sees the letters in strawberry."` → **9 tokens** with `gpt2`.

Split: `The | model | never | sees | the | letters | in | strawberry | .` — every word is one token (the leading space is part of the token, shown as `Ġ`). The model receives `strawberry` as a single ID and never sees its letters. That is why counting the r's needs character-level access it does not have (Lecture 2, §3).

## 2. Multilingual penalty — Basque (euskara) vs. English

| Language | Words | Tokens (`gpt2`) | Tokens per word | Penalty vs. English |
|---|---|---|---|---|
| English | 35 | 38 | 1.09 | — |
| Spanish (course default, for reference) | 40 | 63 | 1.57 | +65.8 % |
| Basque (my language) | 26 | 73 | 2.81 | +92.1 % |

**My multilingual penalty: +92.1 %.** The same content costs almost twice as many tokens in Basque as in English. That means almost double the price and almost double the share of the context window.

Why it happens: GPT-2's BPE vocabulary was trained mostly on English web text, so merges for Basque never fired. Basque is also agglutinative: one word carries many suffixes. For example, `irakurtzen` → `ir | ak | urt | zen`, `fakturatzen` → `f | ak | tur | at | zen` and `testuinguru-leihoan` → `test | uing | uru | - | le | ih | oan`. The Basque paragraph has fewer words than the English one (26 vs. 35) but almost twice the tokens. So word count is a poor proxy for cost: you are billed in tokens. Basque is also penalised more than Spanish (+92 % vs. +66 %), which matches Lecture 2's point that the less a language appears in the tokenizer's training data, the worse the penalty.

## 3. Two tokenizers on four code-ish inputs

| Input | `gpt2` | `bert-base-uncased` |
|---|---|---|
| python function | 26 | 22 |
| JSON blob | 36 | 45 |
| regex-heavy line | 41 | 44 |
| whitespace-heavy | 20 | 5 |

- **Python function (26 vs. 22):** they disagree most on the indentation. GPT-2 keeps every space and newline as tokens (`Ċ`, four separate `Ġ`), because a byte-level tokenizer must be able to reproduce the exact text. BERT's pre-tokenizer throws all whitespace away, so it is shorter but loses the indentation that Python needs to be valid.
- **JSON blob (36 vs. 45):** here GPT-2 is *cheaper*, because its BPE learned merges for frequent JSON punctuation such as `{"`, `":`, `",` and `"}`. BERT splits every quote, colon and brace into its own token. GPT-2 was trained on web text full of JSON/code; BERT's WordPiece was trained on Wikipedia and books.
- **Regex-heavy line (41 vs. 44):** almost a tie, because neither vocabulary has merges for regex syntax: both fall back to roughly one token per symbol (`\`, `s`, `*`). The small gap comes from GPT-2 having merges like `([`, `)\` and `?)`, while BERT always splits punctuation apart. (BERT also lowercases `A-Z` to `a-z`, which changes the meaning of the regex.)
- **Whitespace-heavy (20 vs. 5):** this is the biggest disagreement (4×). GPT-2 spends a token on every tab, newline and run of spaces (nine separate `Ġ` for the gap before `x`). BERT discards all whitespace and keeps only `x = 1 return x`. BERT is cheaper, but it cannot reconstruct the original text, which is fatal for code or whitespace-sensitive formats.

**Takeaway:** a token count depends on the tokenizer. The model and its tokenizer are a matched pair (Lecture 2). The format you send has a token cost: structured JSON tokenises predictably with a code-aware tokenizer, while stray whitespace and non-English text waste tokens.
