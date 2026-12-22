import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from app.generate import CONFIG, ask_llm
from app.factory import build_index
from app.retrieve import load_chunks
from app.verify import verify

K = CONFIG["top_k"]
PAUSE = 4          # seconds between questions, to respect free-tier limits

# Which question set: "dev" (used for tuning), "heldout" (never tune against it),
# "audit" (questions on the Wikimedia audited financial statements)
SETS = {"dev": ("eval/questions.jsonl", "eval/evidence.json"),
        "heldout": ("eval/heldout.jsonl", "eval/heldout_evidence.json"),
        "audit": ("eval/audit.jsonl", "eval/audit_evidence.json")}
parser = argparse.ArgumentParser(description="Answer every question and verify the quotes.")
parser.add_argument("--set", choices=SETS, default="dev")
args = parser.parse_args()
qpath, epath = SETS[args.set]

questions = [json.loads(l) for l in open(qpath, encoding="utf-8") if l.strip()]
evidence = json.load(open(epath, encoding="utf-8"))
docs = json.load(open("eval/docs.json", encoding="utf-8"))
chunks = load_chunks()
RETRIEVER = CONFIG.get("retriever", "bm25")
index = build_index(chunks, RETRIEVER)   # same retriever as the app, all papers together


def norm(t):
    return " ".join(t.lower().split())


def evidence_found(qid, doc_id, top):
    groups = evidence.get(qid, [])
    return all(
        any(c["doc_id"] == doc_id and any(norm(p) in norm(c["text"]) for p in g) for c in top)
        for g in groups
    )


def ask_with_retry(question, top):
    for attempt in range(3):
        try:
            return ask_llm(question, top)
        except Exception as e:
            msg = str(e)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                print("   rate limit, waiting 45 s ...")
                time.sleep(45)
                continue
            return {"error": msg[:300]}
    return {"error": "rate limit: gave up"}


rows = []
for q in questions:
    top = [c for c, _ in index.search(q["question"], k=K)]
    doc_id = docs[q["doc"]]
    found = evidence_found(q["id"], doc_id, top) if q["answerable"] else None
    result = ask_with_retry(q["question"], top)
    if "error" in result:
        print(q["id"], "ERROR:", result["error"])
        rows.append({"id": q["id"], "error": result["error"]})
        continue
    report = verify(result, top)
    ok = sum(1 for r in report if r["ok"])
    rows.append({
        "id": q["id"], "doc": q["doc"], "type": q["type"], "answerable": q["answerable"],
        "question": q["question"], "reference_answer": q["answer"],
        "top_chunks": [c["id"] for c in top], "evidence_in_top": found,
        "abstained": bool(result.get("abstain")), "answer": result.get("answer"),
        "claims_total": len(report), "claims_ok": ok, "report": report,
    })
    print(f'{q["id"]:4} {q["doc"]}/{q["type"]:<12} evidence_in_top{K}={found}  '
          f'abstained={bool(result.get("abstain"))}  claims_ok={ok}/{len(report)}')
    print("     ANSWER:", str(result.get("answer"))[:230])
    print("     REF   :", q["answer"][:230] if q["answer"] else "(unanswerable)")
    time.sleep(PAUSE)

done = [r for r in rows if "error" not in r]
ans = [r for r in done if r["answerable"]]
unans = [r for r in done if not r["answerable"]]
print(f"\n=== SUMMARY ({args.set} set, retriever={RETRIEVER}) ===")
print(f"answerable: evidence in top {K}: {sum(bool(r['evidence_in_top']) for r in ans)}/{len(ans)}")
print(f"answerable: model wrongly abstained: {sum(r['abstained'] for r in ans)}/{len(ans)}  (want 0)")
print(f"unanswerable: model abstained: {sum(r['abstained'] for r in unans)}/{len(unans)}  (want all)")
print(f"quotes verified: {sum(r['claims_ok'] for r in done)}/{sum(r['claims_total'] for r in done)}")
print(f"errors: {len(rows) - len(done)}")

Path("eval/results").mkdir(parents=True, exist_ok=True)
out = Path("eval/results") / f"answers_{datetime.now():%Y%m%d_%H%M}_{args.set}.jsonl"
with open(out, "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("saved to", out)
