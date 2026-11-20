import json
import sys

from app.generate import CONFIG, ask_llm
from app.retrieve import BM25Index, load_chunks
from app.verify import verify

doc_name = sys.argv[1]                       # paper1, paper2, paper3, or all
question = " ".join(sys.argv[2:])

docs = json.load(open("eval/docs.json", encoding="utf-8"))
chunks = load_chunks()
if doc_name != "all":
    chunks = [c for c in chunks if c["doc_id"] == docs[doc_name]]

index = BM25Index(chunks)
top = [c for c, _ in index.search(question, k=CONFIG["top_k"])]
print("Retrieved:", [(c["id"][-4:], "page %d" % c["page"]) for c in top])

result = ask_llm(question, top)
report = verify(result, top)

print("\nANSWER:", result.get("answer"))
print("ABSTAINED:", result.get("abstain"))
for r in report:
    mark = "OK  " if r["ok"] else "FAIL"
    print(f'  [{mark}] page {r["page"]}  score {r["score"]}  | {r["claim"].get("text")}')
    print(f'         quote: "{r["claim"].get("quote")}"')
