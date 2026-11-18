import json

from app.retrieve import BM25Index, expand_with_neighbors, load_chunks

K = 5
MAX_K = 10
BUDGET = 4          # most chunks we allow in the context
WINDOWS = [0, 1]    # 0 = retrieved chunks only, 1 = plus one neighbour each side

questions = [json.loads(line) for line in open("eval/questions.jsonl", encoding="utf-8")]
evidence = json.load(open("eval/evidence.json", encoding="utf-8"))
chunks = load_chunks()
index = BM25Index(chunks)


def norm(text):
    return " ".join(text.lower().split())


def has(chunk, group):
    t = norm(chunk["text"])
    return any(norm(s) in t for s in group)


# Sanity check on the test itself
for qid, groups in evidence.items():
    for g in groups:
        if not any(has(c, g) for c in chunks):
            print(f"WARNING {qid}: evidence {g} not found in any chunk")

answerable = [q for q in questions if q["answerable"] and q["id"] in evidence]
missing = [q["id"] for q in questions if q["answerable"] and q["id"] not in evidence]
if missing:
    print("Skipped (no entry in evidence.json):", missing)

for window in WINDOWS:
    print(f"\n=== neighbour window = {window} ===")
    hits, in_budget, rr, sizes = 0, 0, [], []
    for q in answerable:
        results = [c for c, _ in index.search(q["question"], k=MAX_K)]
        groups = evidence[q["id"]]
        rank, size = None, None
        for k in range(1, MAX_K + 1):
            context = expand_with_neighbors(results[:k], chunks, window)
            if all(any(has(c, g) for c in context) for g in groups):
                rank, size = k, len(context)
                break
        rr.append(1 / rank if rank else 0)
        hits += bool(rank and rank <= K)
        in_budget += bool(size and size <= BUDGET)
        if size:
            sizes.append(size)
        print(f'{q["id"]} [{q["type"]}]  evidence-rank: {rank}   chunks in context: {size}')
    n = len(answerable)
    avg = sum(sizes) / len(sizes) if sizes else 0
    print(f"Recall@{K}: {hits}/{n}   MRR: {sum(rr) / n:.2f}   avg chunks (solved only): {avg:.1f}")
    print(f"Solved within a budget of {BUDGET} chunks: {in_budget}/{n}")