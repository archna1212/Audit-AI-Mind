import argparse
import json

from app.dense import DenseIndex, HybridIndex
from app.rerank import RerankIndex
from app.retrieve import BM25Index, load_chunks

MAX_K = 10
K = 5
BUDGET = 4

SETS = {"dev": ("eval/questions.jsonl", "eval/evidence.json"),
        "heldout": ("eval/heldout.jsonl", "eval/heldout_evidence.json"),
        "audit": ("eval/audit.jsonl", "eval/audit_evidence.json")}
parser = argparse.ArgumentParser(description="Rank of the first chunk holding the evidence, per method.")
parser.add_argument("--set", choices=SETS, default="dev")
args = parser.parse_args()
qpath, epath = SETS[args.set]

questions = [json.loads(l) for l in open(qpath, encoding="utf-8") if l.strip()]
evidence = json.load(open(epath, encoding="utf-8"))
docs = json.load(open("eval/docs.json", encoding="utf-8"))
chunks = load_chunks()

bm25 = BM25Index(chunks)
dense = DenseIndex(chunks)
hybrid = HybridIndex(bm25, dense)
methods = {"bm25": bm25, "dense": dense, "hybrid": hybrid, "+rerank": RerankIndex(hybrid)}


def norm(t):
    return " ".join(t.lower().split())


def has(chunk, group, doc_id):
    if chunk["doc_id"] != doc_id:
        return False
    t = norm(chunk["text"])
    return any(norm(s) in t for s in group)


def first_rank(results, groups, doc_id):
    for k in range(1, len(results) + 1):
        top = results[:k]
        if all(any(has(c, g, doc_id) for c in top) for g in groups):
            return k
    return None


qs = [q for q in questions if q["answerable"] and q["id"] in evidence]
ranks = {m: {} for m in methods}
for q in qs:
    did = docs[q["doc"]]
    for name, idx in methods.items():
        results = [c for c, _ in idx.search(q["question"], k=MAX_K)]
        ranks[name][q["id"]] = first_rank(results, evidence[q["id"]], did)

print(f"set: {args.set}   index: {len(chunks)} chunks")
print("question       " + "  ".join(f"{m:>7}" for m in methods))
for q in qs:
    row = "  ".join(f"{str(ranks[m][q['id']]):>7}" for m in methods)
    print(f"{q['id']:<5}{q['doc']:<7}    {row}   [{q['type']}]")

n = len(qs)
print()
for m in methods:
    r = ranks[m]
    rec = sum(1 for v in r.values() if v and v <= K)
    bud = sum(1 for v in r.values() if v and v <= BUDGET)
    mrr = sum(1 / v for v in r.values() if v) / n
    print(f"{m:<7} Recall@{K}: {rec}/{n}   MRR: {mrr:.2f}   within budget ({BUDGET}): {bud}/{n}")
