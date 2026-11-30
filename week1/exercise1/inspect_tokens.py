"""Show the actual token splits behind the counts printed by ex_01_tokenise.py."""
from transformers import AutoTokenizer
import ex_01_tokenise as ex

ES = ("Un gran modelo de lenguaje lee el texto como tokens, no como palabras. "
      "El número de tokens — no el de palabras — es lo que se te factura y lo "
      "que tiene que caber en la ventana de contexto.")

a = AutoTokenizer.from_pretrained(ex.TOKENIZER_A)
b = AutoTokenizer.from_pretrained(ex.TOKENIZER_B)
show = lambda t, s: t.convert_ids_to_tokens(t.encode(s, add_special_tokens=False))

print("strawberry demo:", show(a, "The model never sees the letters in strawberry."))
en = len(show(a, ex.PARAGRAPH_EN))
for name, txt in [("English", ex.PARAGRAPH_EN), ("Spanish", ES), ("Basque", ex.PARAGRAPH_MINE)]:
    n = len(show(a, txt))
    print(f"\n{name}: {len(txt.split())} words, {n} tokens, {n/len(txt.split()):.2f} tok/word, penalty {(n-en)/en:+.1%}")
    print(show(a, txt))
for label, s in ex.CODE_SAMPLES.items():
    print(f"\n== {label}\n  gpt2: {show(a, s)}\n  bert: {show(b, s)}")
