"""Same call as call.py, repeated N times at several temperatures, to see what the dial changes.

Usage:  .venv/bin/python temperature.py [runs]     (reads OPENAI_ENDPOINT / OPENAI_API_KEY / MODEL from .env)
"""
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(base_url=os.environ["OPENAI_ENDPOINT"], api_key=os.environ["OPENAI_API_KEY"])
model = os.environ["MODEL"]
runs = int(sys.argv[1]) if len(sys.argv) > 1 else 5

print(f"model: {model}")
for temp in (0.0, 1.5):
    print(f"\n=== temperature={temp} ===")
    for i in range(1, runs + 1):
        r = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a terse assistant."},
                {"role": "user", "content": "Say hello in one sentence."},
            ],
            temperature=temp,
        )
        print(f"  run {i}: {r.choices[0].message.content!r}  (completion_tokens={r.usage.completion_tokens})")
