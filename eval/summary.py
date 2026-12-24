"""Summarise the latest saved evaluation run of each question set.

    python -m eval.summary

Counts come from the result files in eval/results; "correct" and "wrong" come from
the hand review recorded in eval/reviews.json (None if that run was not reviewed).
"""
import json
from pathlib import Path

RESULTS = Path("eval/results")
REVIEWS = Path("eval/reviews.json")
SETS = {"dev": "Development (used for tuning)",
        "heldout": "Held out (never tuned on)",
        "audit": "Audit document"}


def latest(set_name):
    files = sorted(RESULTS.glob(f"answers_*_{set_name}.jsonl"))
    return files[-1] if files else None


def summarise(path):
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    done = [r for r in rows if "error" not in r]
    ans = [r for r in done if r["answerable"]]
    traps = [r for r in done if not r["answerable"]]
    review = {}
    if REVIEWS.exists():
        review = json.loads(REVIEWS.read_text(encoding="utf-8")).get(path.name, {})
    return {
        "file": path.name,
        "answerable": len(ans),
        "answered": sum(1 for r in ans if not r["abstained"]),
        "declined": sum(1 for r in ans if r["abstained"]),
        "evidence_retrieved": sum(1 for r in ans if r["evidence_in_top"]),
        "traps": len(traps),
        "traps_declined": sum(1 for r in traps if r["abstained"]),
        "quotes": sum(r["claims_total"] for r in done),
        "quotes_verified": sum(r["claims_ok"] for r in done),
        "errors": len(rows) - len(done),
        "correct": review.get("correct"),
        "wrong": review.get("wrong"),
    }


def all_sets():
    """[(label, summary)] for every set that has a saved run."""
    out = []
    for name, label in SETS.items():
        path = latest(name)
        if path:
            out.append((label, summarise(path)))
    return out


if __name__ == "__main__":
    for label, s in all_sets():
        print(f"{label}  [{s['file']}]")
        print(f"  correct {s['correct']}/{s['answerable']}  wrong {s['wrong']}  "
              f"declined {s['declined']}  traps declined {s['traps_declined']}/{s['traps']}  "
              f"evidence retrieved {s['evidence_retrieved']}/{s['answerable']}  "
              f"quotes verified {s['quotes_verified']}/{s['quotes']}")
