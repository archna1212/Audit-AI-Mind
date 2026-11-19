import json

new = [
    {"id": "q16", "doc": "paper2", "type": "fact",
     "question": "How many parallel attention heads does the base Transformer use, and what is the key and value dimension in each head?",
     "answer": "8 heads, with d_k = d_v = 64", "pages": [5], "answerable": True},
    {"id": "q17", "doc": "paper3", "type": "table",
     "question": "What are the leading-order cross-section ratios to the Standard Model for the two benchmark points?",
     "answer": "1.27 times SM for the first benchmark and 3.69 times SM for the second",
     "pages": [7], "answerable": True},
]

path = "eval/questions.jsonl"
text = open(path, encoding="utf-8").read()
have = {json.loads(line)["id"] for line in text.splitlines() if line.strip()}
if text and not text.endswith("\n"):
    text += "\n"
for q in new:
    if q["id"] in have:
        print(q["id"], "already present, skipped")
    else:
        text += json.dumps(q, ensure_ascii=False) + "\n"
        print(q["id"], "added")
open(path, "w", encoding="utf-8").write(text)