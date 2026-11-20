import json

QPATH, EPATH = "eval/questions.jsonl", "eval/evidence.json"
TYPES = ["fact", "method", "figure", "table", "multi", "paraphrase", "unanswerable"]

questions = [json.loads(l) for l in open(QPATH, encoding="utf-8") if l.strip()]
evidence = json.load(open(EPATH, encoding="utf-8"))
docs = json.load(open("eval/docs.json", encoding="utf-8"))
qid = "q%02d" % (max(int(q["id"][1:]) for q in questions) + 1)
print("Adding", qid)

doc = input("paper (%s): " % "/".join(docs)).strip()
qtype = input("type %s: " % TYPES).strip()
question = input("question (your own words): ").strip()
answerable = qtype != "unanswerable"
answer, pages, groups = "", [], []
if answerable:
    answer = input("reference answer: ").strip()
    pages = [int(p) for p in input("page numbers, comma separated: ").split(",")]
    print("Evidence = phrases the retrieved text must contain. One fact per group;")
    print("separate alternative wordings with ' | '. Empty line when done.")
    while True:
        line = input("evidence group: ").strip()
        if not line:
            break
        groups.append([p.strip().lower() for p in line.split("|") if p.strip()])

assert doc in docs and qtype in TYPES, "unknown paper or type"
entry = {"id": qid, "doc": doc, "type": qtype, "question": question,
         "answer": answer, "pages": pages, "answerable": answerable}
print(json.dumps(entry, ensure_ascii=False, indent=1), groups)

if answerable:       # warn if a phrase is not in the extracted text of that paper
    text = ""
    for l in open("data/chunks/%s.jsonl" % docs[doc], encoding="utf-8"):
        text += " ".join(json.loads(l)["text"].lower().split()) + " "
    for g in groups:
        if not any(" ".join(p.split()) in text for p in g):
            print("WARNING: none of", g, "appears in the extracted text of", doc)

if input("save? (y/n): ").strip().lower() == "y":
    with open(QPATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    if groups:
        evidence[qid] = groups
        json.dump(evidence, open(EPATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved", qid)
    