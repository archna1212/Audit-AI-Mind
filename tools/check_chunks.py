import json
import re
import sys

path = sys.argv[1]
rows = [json.loads(line) for line in open(path, encoding="utf-8")]

print("chunks:", len(rows))
words = [r["word_count"] for r in rows]
print("words per chunk: min", min(words), "max", max(words))

checks = {
    "arXiv stamp": r"arXiv:2412",
    "reference list": r"\[1\] R\. Bommasani",
    "broken words": r"[a-z]- [a-z]",
}
for name, pattern in checks.items():
    hits = [r["id"][-4:] for r in rows if re.search(pattern, r["text"])]
    print(f"{name}: {len(hits)} chunks {hits}")