"""Retrieval ablation: each search method in turn, on every answerable question,
with 95% bootstrap intervals and a paired comparison of each step with the one before.

    python -m eval.ablation            # prints the table and writes eval/results/ablation.md

No model calls: only the local search models run, so it is free and takes about a minute.
"""
import json
from pathlib import Path

from app.dense import DenseIndex, HybridIndex
from app.rerank import RerankIndex
from app.retrieve import BM25Index, load_chunks
from eval.metrics import bootstrap_ci, first_rank, mrr, paired_bootstrap_diff, recall_at_k

SETS = [("dev", "eval/questions.jsonl", "eval/evidence.json"),
        ("held-out", "eval/heldout.jsonl", "eval/heldout_evidence.json"),
        ("audit", "eval/audit.jsonl", "eval/audit_evidence.json")]
OUT = Path("eval/results/ablation.md")
MAX_K = 10


def load_questions():
    docs = json.load(open("eval/docs.json", encoding="utf-8"))
    out = []
    for name, qpath, epath in SETS:
        evidence = json.load(open(epath, encoding="utf-8"))
        for line in open(qpath, encoding="utf-8"):
            if line.strip():
                q = json.loads(line)
                if q["answerable"] and q["id"] in evidence:
                    out.append({**q, "set": name, "doc_id": docs[q["doc"]],
                                "evidence": evidence[q["id"]]})
    return out


def fmt(value, ci):
    return f"{value:.2f} [{ci[0]:.2f}, {ci[1]:.2f}]"


def main():
    chunks = load_chunks()
    bm25 = BM25Index(chunks)
    dense = DenseIndex(chunks)
    hybrid = HybridIndex(bm25, dense)
    methods = {"Keyword only (BM25)": bm25,
               "Embeddings only": dense,
               "Hybrid (rank fusion)": hybrid,
               "Hybrid + re-ranker (used)": RerankIndex(hybrid)}

    questions = load_questions()
    ranks = {}
    for name, index in methods.items():
        ranks[name] = [first_rank([c for c, _ in index.search(q["question"], k=MAX_K)],
                                  q["evidence"], q["doc_id"]) for q in questions]

    n = len(questions)
    lines = [f"Retrieval on all {n} answerable questions ({len(chunks)} chunks from "
             f"{len({c['doc_id'] for c in chunks})} documents, including a decoy). "
             "Brackets: 95% bootstrap interval over questions.", "",
             "| Method | Recall@1 | Recall@5 | MRR | MRR change vs row above |",
             "|---|---|---|---|---|"]
    previous = None
    for name, r in ranks.items():
        r1 = lambda x: recall_at_k(x, 1)
        r5 = lambda x: recall_at_k(x, 5)
        change = "n/a"
        if previous:
            d, lo, hi = paired_bootstrap_diff(r, ranks[previous], mrr)
            change = f"{d:+.2f} [{lo:+.2f}, {hi:+.2f}]"
        lines.append(f"| {name} | {fmt(r1(r), bootstrap_ci(r, r1))} | "
                     f"{fmt(r5(r), bootstrap_ci(r, r5))} | {fmt(mrr(r), bootstrap_ci(r, mrr))} | {change} |")
        previous = name

    first, last = list(ranks)[0], list(ranks)[-1]
    d, lo, hi = paired_bootstrap_diff(ranks[last], ranks[first], mrr)
    lines += ["", f"Re-ranked hybrid vs keyword only, MRR: {d:+.2f} [{lo:+.2f}, {hi:+.2f}].", ""]

    lines += ["Recall@5 by question set and by question type (counts):", "",
              "| Group | n | " + " | ".join(methods) + " |",
              "|---|---|" + "---|" * len(methods)]
    groups = [("set", s) for s, _, _ in SETS] + [("type", t) for t in sorted({q["type"] for q in questions})]
    for key, value in groups:
        idx = [i for i, q in enumerate(questions) if q[key] == value]
        cells = [f"{sum(1 for i in idx if ranks[m][i] and ranks[m][i] <= 5)}" for m in methods]
        lines.append(f"| {key}: {value} | {len(idx)} | " + " | ".join(cells) + " |")

    lines += ["", "Rank of the evidence per question (None: not in the top 10):", "",
              "| Question | Set | Type | " + " | ".join(methods) + " |",
              "|---|---|---|" + "---|" * len(methods)]
    for i, q in enumerate(questions):
        lines.append(f"| {q['id']} | {q['set']} | {q['type']} | "
                     + " | ".join(str(ranks[m][i]) for m in methods) + " |")

    text = "\n".join(lines) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(text)
    print(f"written to {OUT}")


if __name__ == "__main__":
    main()
