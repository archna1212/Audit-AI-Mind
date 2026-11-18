import json
from collections import Counter

rows = [json.loads(line) for line in open("eval/questions.jsonl", encoding="utf-8")]
print("questions:", len(rows))
print("by type:", dict(Counter(r["type"] for r in rows)))
print("answerable:", sum(r["answerable"] for r in rows),
      "| unanswerable:", sum(not r["answerable"] for r in rows))
      