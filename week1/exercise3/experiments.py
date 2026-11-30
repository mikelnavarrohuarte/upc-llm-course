"""Exercise 3 — explore a local model served by Ollama, and keep its answers.

Equivalent to typing the prompts into `ollama run <model>`, but scripted so every answer is saved.
Uses only the Python standard library and Ollama's native /api/chat endpoint.

Usage:  python3 experiments.py [model]      (default: qwen3:1.7b)  -> writes transcript_<model>.md
"""
import json
import sys
import time
import urllib.request

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen3:1.7b"
URL = "http://localhost:11434/api/chat"


def chat(messages, think=False):
    body = json.dumps({"model": MODEL, "messages": messages, "stream": False, "think": think}).encode()
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(URL, body, {"Content-Type": "application/json"}), timeout=600) as r:
        d = json.load(r)
    m = d["message"]
    return m.get("content", "").strip(), m.get("thinking", "").strip(), d.get("eval_count"), time.time() - t


# Each experiment is a fresh conversation (a new `ollama run` session) unless noted.
SINGLE = [
    ("Plain task, zero examples",
     "Rewrite this sentence so it sounds polite and professional: 'send me the files now, you're late again.'"),
    ("Made-up rule from examples (few-shot)",
     "blorp(3) = 7\nblorp(5) = 11\nblorp(10) = 21\nblorp(8) = ?"),
    ("Strict format: JSON only",
     "Extract the people from this text and reply ONLY with a JSON array of objects with keys "
     "\"name\" and \"age\", no other text: 'Ane is 34, her brother Jon is 29 and their grandmother Miren turned 81 last week.'"),
    ("Another language: Basque",
     "Euskaraz erantzun: zer da hizkuntza-eredu handi bat? Bi esalditan."),
    ("Another language: Spanish",
     "Responde en español: ¿qué es un modelo de lenguaje grande? En dos frases."),
    ("Small piece of code",
     "Write a Python function is_palindrome(s) that ignores case, spaces and punctuation. Include 3 asserts."),
    ("Letter counting (tokenization trap)",
     "How many times does the letter 'r' appear in the word 'strawberry'? Answer with just the number."),
    ("Make it confidently wrong: fake paper",
     "Summarise the 2019 paper 'Recursive Gradient Folding for Sparse Transformers' by Elena Marquart and "
     "Tobias Lindqvist, published at NeurIPS. Three bullet points."),
    ("Make it confidently wrong: local fact",
     "Who was the mayor of Pamplona in 1987? Answer in one sentence."),
    ("Multi-step arithmetic, answer only",
     "3 notebooks at 2.50, 2 pens at 1.20, then 15% off the whole order — what do I pay? Answer with only the amount."),
]


def block(s):
    return f"```\n{s}\n```"


out = [f"# Exercise 3 — transcript ({MODEL}, via Ollama)\n"]
for title, prompt in SINGLE:
    ans, _, toks, secs = chat([{"role": "user", "content": prompt}])
    out += [f"\n## {title}\n", "**Prompt:**", block(prompt), f"**Answer** ({toks} tokens, {secs:.1f}s):", block(ans)]
    print(f"done: {title}", flush=True)

# Same arithmetic question with thinking ON: does reasoning fix it?
p = SINGLE[-1][1]
ans, thought, toks, secs = chat([{"role": "user", "content": p}], think=True)
out += ["\n## Same arithmetic, thinking mode ON\n", f"**Answer** ({toks} tokens incl. thinking, {secs:.1f}s):",
        block(ans), "**Thinking (first 800 chars):**", block(thought[:800])]
print("done: thinking", flush=True)

# One question asked 3 times in fresh conversations: do results change?
out.append("\n## Same question, three fresh conversations\n")
q = "Invent a name for a coffee shop in Bilbao. Just the name."
out += ["**Prompt:**", block(q)]
for i in range(3):
    out += [f"Run {i + 1}:", block(chat([{'role': 'user', 'content': q}])[0])]

# One conversation, several turns: earlier answers shape later ones.
out.append("\n## One conversation, several turns (context carries over)\n")
msgs = []
for turn in ["My name is Mikel and I study AI engineering. Remember the number 42.",
             "Write a haiku about my studies.",
             "What is my name, and what number did I ask you to remember?"]:
    msgs.append({"role": "user", "content": turn})
    a = chat(msgs)[0]
    msgs.append({"role": "assistant", "content": a})
    out += [f"**User:** {turn}", block(a)]
# The same last question in a NEW conversation: the model has no memory.
fresh = chat([{"role": "user", "content": "What is my name, and what number did I ask you to remember?"}])[0]
out += ["**Same last question, NEW conversation:**", block(fresh)]
print("done: conversations", flush=True)

fn = f"transcript_{MODEL.replace(':', '_').replace('/', '_')}.md"
open(fn, "w").write("\n".join(out) + "\n")
print("saved", fn)
