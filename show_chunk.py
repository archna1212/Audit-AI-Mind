import json
import sys
from pathlib import Path

target = sys.argv[1]            # for example b51dea9ba03df273-0014
for f in Path("data/chunks").glob("*.jsonl"):
    for line in open(f, encoding="utf-8"):
        c = json.loads(line)
        if c["id"] == target:
            print(f'{c["id"]} | page {c["page"]} | {c["word_count"]} words\n')
            print(c["text"])
            sys.exit()
print("not found:", target)