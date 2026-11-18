import json
import sys

from app.retrieve import BM25Index, load_chunks

qid = sys.argv[1]
K = 10

rows = [json.loads(line) for line in open("eval/questions.jsonl", encoding="utf-8")]
questions = {r["id"]: r for r in rows}
evidence = json.load(open("eval/evidence.json", encoding="utf-8"))
q, groups = questions[qid], evidence[qid]


def norm(text):
    return " ".join(text.lower().split())


def has(chunk, group):
    t = norm(chunk["text"])
    return any(norm(s) in t for s in group)


index = BM25Index(load_chunks())
print("QUESTION:", q["question"])
print("WANTED PAGES:", q["pages"], "| EVIDENCE GROUPS:", groups)

print("\nWhere the evidence actually lives (all chunks):")
for c in index.chunks:
    found = [i for i, g in enumerate(groups) if has(c, g)]
    if found:
        print(f'  chunk {c["id"][-4:]}  page {c["page"]}  contains groups {found}')

print("\nTop results:")
for rank, (c, score) in enumerate(index.search(q["question"], k=K), 1):
    found = [i for i, g in enumerate(groups) if has(c, g)]
    print(f'{rank:2d}  chunk {c["id"][-4:]}  page {c["page"]}  score {score:5.2f}  groups {found}  | {c["text"][:70]}')