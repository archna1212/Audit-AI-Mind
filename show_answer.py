import json
import sys
from pathlib import Path

qid = sys.argv[1]
latest = sorted(Path("eval/results").glob("answers_*.jsonl"))[-1]
for line in open(latest, encoding="utf-8"):
    r = json.loads(line)
    if r["id"] == qid:
        print("FILE:", latest.name)
        print("QUESTION:", r["question"])
        print("TOP CHUNKS:", [c[-4:] for c in r["top_chunks"]], "| evidence in top:", r["evidence_in_top"])
        print("\nANSWER (full):", r["answer"])
        print("\nREFERENCE:", r["reference_answer"])
        for x in r["report"]:
            print("\n[%s] chunk %s page %s score %s" % ("OK" if x["ok"] else "FAIL", x["claim"].get("chunk_id", "")[-4:], x["page"], x["score"]))
            print("  claim:", x["claim"].get("text"))
            print("  quote:", x["claim"].get("quote"))
        break
