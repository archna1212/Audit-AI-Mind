"""Audit AI Mind: the web page.

    streamlit run streamlit_app.py

The page only draws things. Reading PDFs, searching, answering and checking quotes
all happen in app/service.py, which the JSON API (app/api.py) uses too.
"""
import os
import re

import streamlit as st

st.set_page_config(page_title="Audit AI Mind", page_icon="🔎", layout="wide")

MAX_QUESTIONS_PER_SESSION = 25
MAX_UPLOADS_PER_SESSION = 3
BUSY_WORDS = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")
EXAMPLES = [
    "What were the Foundation's total liabilities at June 30, 2026?",
    "How much revenue came from Wikimedia Enterprise contracts in the year ended June 30, 2025?",
    "What were salaries and wages in fiscal year 2026?",
    "How much did the Foundation pay its auditor in fees?",
]


def load_secrets():
    """On Streamlit Community Cloud the API key is a secret; the app reads it from
    the environment, as it does locally from .env."""
    try:
        for key, value in st.secrets.items():
            if isinstance(value, str):
                os.environ.setdefault(key, value)
    except Exception:            # no secrets file: a local run, .env is used instead
        pass


@st.cache_resource(show_spinner="Starting up: loading the search models and reading the sample document…")
def get_service():
    """Load the service once per server process, shared by every visitor."""
    from app import service
    service.startup()
    service.warm_up()
    return service


def safe(text):
    """Escape characters Streamlit's markdown would treat as formatting. Without this,
    two dollar amounts on one line are rendered as a maths formula."""
    return re.sub(r"([\\`*_\[\]<>#|$~])", r"\\\1", text or "")


# --- actions ---------------------------------------------------------------------------

def use_example(question):
    st.session_state.question = question
    st.session_state.run = True


def request_run():
    st.session_state.run = True


def ask(service, question, doc_ids):
    """Run one question and store the outcome in the session."""
    question = (question or "").strip()
    if len(question) < 3:
        return {"error": "Please type a question (at least 3 characters)."}
    if st.session_state.asked >= MAX_QUESTIONS_PER_SESSION:
        return {"error": f"This demo allows {MAX_QUESTIONS_PER_SESSION} questions per visit. "
                         "Reload the page to start a new visit."}
    st.session_state.asked += 1
    try:
        return {"question": question, "data": service.answer(question, doc_ids)}
    except service.Busy as e:
        return {"error": str(e).capitalize() + "."}
    except LookupError:
        return {"error": "That document is no longer available. Please choose another one."}
    except ValueError as e:
        return {"error": str(e).capitalize() + "."}
    except Exception as e:
        if any(k in str(e) for k in BUSY_WORDS):
            return {"error": "The language model is busy or over its free daily limit. "
                             "Please try again in a minute."}
        return {"error": "Something went wrong while answering. Please try again."}


def add_upload(service, file):
    if st.session_state.uploads >= MAX_UPLOADS_PER_SESSION:
        return None, f"This demo allows {MAX_UPLOADS_PER_SESSION} uploads per visit."
    try:
        doc = service.add_document(file.getvalue(), name=file.name)
    except ValueError as e:
        return None, "Could not add this file: " + str(e) + "."
    st.session_state.uploads += 1
    if doc["doc_id"] not in st.session_state.my_docs:
        st.session_state.my_docs.append(doc["doc_id"])
    return doc, None


# --- drawing ---------------------------------------------------------------------------

def show_result(result, model_name):
    if "error" in result:
        st.error(result["error"])
        return
    data = result["data"]
    st.markdown("**Question:** " + safe(result["question"]))

    if data["abstained"]:
        st.warning("**Not found in the document.** " + safe(data["answer"]), icon="🔍")
    else:
        with st.container(border=True):
            st.markdown("#### Answer")
            st.markdown(safe(data["answer"]))

    claims = data["claims"]
    if data["unverified_claims"]:
        st.error(f"{data['unverified_claims']} of {len(claims)} quotes could not be found in "
                 "the source text. Treat this answer with caution.", icon="⚠️")
    if claims:
        st.markdown("#### " + ("Related passages (they do not answer the question)"
                               if data["abstained"] else "Evidence"))
        for c in claims:
            with st.container(border=True):
                mark = "✅ Quote found in the document" if c["verified"] else "⚠️ Quote NOT found in the document"
                where = " · ".join(x for x in [f"page {c['page']}" if c["page"] else None,
                                               c.get("document")] if x)
                st.markdown(f"**{mark}**" + (f" · {safe(where)}" if where else ""))
                st.markdown("> " + safe((c["quote"] or "").replace("\n", " ")))
                if c.get("text"):
                    st.caption("Supports: " + safe(c["text"]))

    with st.expander(f"The {len(data['retrieved'])} passages the model was given"):
        st.caption("The model may use only these passages. If the answer is not in them, "
                   "it is told to say so.")
        for n, p in enumerate(data["retrieved"], start=1):
            pages = f"page {p['page']}" if p["page"] == p["page_end"] else f"pages {p['page']}–{p['page_end']}"
            st.markdown(f"**Passage {n}** · {pages} · {safe(p.get('document') or '')}")
            st.code(p["text"], language=None, wrap_lines=True)

    verified = sum(1 for c in claims if c["verified"])
    st.caption(f"Answered in {data['latency_ms'] / 1000:.1f} s · {len(data['retrieved'])} passages read · "
               f"{verified} of {len(claims)} quotes verified · model: {model_name}")


def tab_ask(service, docs, model_name):
    names = {d["doc_id"]: d["name"] for d in docs}
    scope = st.session_state.get("scope", "all")
    if scope != "all" and scope not in names:
        scope = "all"
    doc_ids = list(names) if scope == "all" else [scope]

    st.markdown("Ask a question about the selected document. The answer comes **only** from "
                "that document, with the page and the exact quote it relies on. Each quote is "
                "then checked against the source text.")
    with st.form("ask", border=False):
        left, right = st.columns([6, 1], vertical_alignment="bottom")
        left.text_input("Your question", key="question", max_chars=500,
                        placeholder="For example: What were total liabilities at year end?")
        right.form_submit_button("Ask", type="primary", on_click=request_run,
                                 width="stretch")

    if any(d["seed"] for d in docs):
        st.caption("Try one of these on the Wikimedia report (the last one is a trap: "
                   "the report does not say):")
        for column, example in zip(st.columns(2) * 2, EXAMPLES):
            column.button(example, on_click=use_example, args=(example,),
                          width="stretch")

    if st.session_state.pop("run", False):
        with st.spinner("Searching the document, answering, and checking every quote…"):
            st.session_state.result = ask(service, st.session_state.get("question"), doc_ids)

    if st.session_state.result:
        st.divider()
        show_result(st.session_state.result, model_name)


def tab_how(config):
    st.markdown("#### Four steps, and where each one can fail")
    st.graphviz_chart("""
        digraph {
            rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#eef3f8", fontname="Helvetica"];
            pdf [label="PDF"]; read [label="1. Read\\nparagraphs + table rows"];
            find [label="2. Find\\nkeyword + meaning search,\\nthen re-rank"];
            answer [label="3. Answer\\nfrom 5 passages only,\\nwith quotes"];
            check [label="4. Check\\nevery quote against\\nthe source"];
            out [label="Answer with\\nverified evidence,\\nor 'not found'"];
            pdf -> read -> find -> answer -> check -> out;
        }""")
    st.markdown(f"""
1. **Read the PDF.** Text pages become paragraphs. Pages that are mostly figures, such as a
   balance sheet, are read in *table mode*: each row is rebuilt from the positions of the
   words on the page and keeps its column headings, so a number stays attached to its year.
2. **Find the relevant passages.** Keyword search (BM25) and meaning-based search
   (`bge-small-en-v1.5` embeddings) are merged with reciprocal rank fusion. A cross-encoder
   (`ms-marco-MiniLM-L-6-v2`) then re-reads the top 20 beside the question and keeps the
   best {config["top_k"]}.
3. **Answer from those passages only.** The model (`{config["model"]}`) must cite a passage
   and an exact quote for every claim, and must decline when the passages do not answer
   the question.
4. **Check every quote.** Each quote is matched against the passage it cites. Small wording
   differences from PDF extraction are tolerated, but **every number must match exactly**.

#### Decisions that came from measuring

- **Numbers are checked exactly.** A unit test showed the first verifier accepted
  "16 GPUs" when the source said "12 GPUs": one wrong digit is only 2% of a long quote,
  so fuzzy matching let it through.
- **Tables get their own reader.** On the audit report, the paragraph reader silently
  dropped the row *Total Liabilities* (too few words) and every column heading. Without
  headings the model cannot tell the 2026 column from 2025.
- **The evaluation runs the same search as the app.** For a while the evaluation script
  used keyword search while the app used hybrid search. The numbers looked fine and
  described the wrong system. Both now build their index from one setting.
- **A held-out question set.** The development questions were used for tuning, so a
  separate set that is never tuned on gives the honest figure.
- **A larger re-ranker was rejected.** It was 6 to 18 times slower on CPU and no better.

#### What it does not do

A question worded very differently from the document can miss the right passage.
Superscripts are flattened (10⁷ reads as "107"). The model will not interpret audit
language with outside knowledge. A verified quote proves the words are in the document,
not that the model read the right column. Scanned PDFs (images of text) are not supported.
""")


def tab_evaluation():
    from eval.summary import all_sets
    sets = all_sets()
    if not sets:
        st.info("No saved evaluation runs were found.")
        return
    st.markdown("Each run sends every question through the full pipeline. The counts below are "
                "read from the saved result files; *correct* and *wrong* come from reading each "
                "answer against its reference answer.")
    rows = []
    for label, s in sets:
        rows.append({
            "Question set": label,
            "Correct": f"{s['correct']} of {s['answerable']}" if s["correct"] is not None else "not reviewed",
            "Wrong": s["wrong"] if s["wrong"] is not None else "–",
            "Declined, though answerable": s["declined"],
            "Traps declined": f"{s['traps_declined']} of {s['traps']}",
            "Evidence retrieved": f"{s['evidence_retrieved']} of {s['answerable']}",
            "Quotes verified": f"{s['quotes_verified']} of {s['quotes']}",
        })
    st.dataframe(rows, hide_index=True, width="stretch")
    st.markdown("""
- **Traps** are questions the document cannot answer. The right behaviour is to decline.
- **Wrong** is the number that matters most for an audit tool. So far, when the system
  has failed, it has declined rather than given a wrong answer.
- The sets are small (4 to 15 answerable questions), so these are counts, not
  percentages. One question changes the held-out result by a quarter.
- The development set was used for tuning; the held-out set never was. The audit set
  is on the Wikimedia report loaded in this app.

The full history of experiments, including the ones that did not help, is in `NOTES.md`
in the repository.
""")


def sidebar(service, docs):
    with st.sidebar:
        st.header("Document")
        options = (["all"] if len(docs) > 1 else []) + [d["doc_id"] for d in docs]
        labels = {"all": "All documents", **{d["doc_id"]: d["name"] for d in docs}}
        if "next_scope" in st.session_state:          # set by an upload in the previous run
            st.session_state.scope = st.session_state.pop("next_scope")
        if st.session_state.get("scope") not in options:
            st.session_state.scope = options[0]
        st.radio("Search in", options, key="scope", format_func=labels.get,
                 label_visibility="collapsed")

        st.divider()
        st.subheader("Add your own PDF")
        file = st.file_uploader("PDF", type=["pdf"], label_visibility="collapsed")
        if st.button("Add document", disabled=file is None, width="stretch"):
            with st.spinner("Reading the PDF…"):
                doc, error = add_upload(service, file)
            if error:
                st.error(error)
            else:
                st.session_state.next_scope = doc["doc_id"]   # select it on the next run
                st.session_state.result = None
                st.rerun()
        st.caption("Up to 15 MB and 60 pages, with selectable text (not a scan). "
                   "**Only you can see your upload.** The PDF is not kept, only its text, "
                   "and that is deleted when the app restarts. Please do not upload "
                   "confidential documents to a public demo.")


def main():
    load_secrets()
    from app.generate import CONFIG          # also loads .env for a local run

    for key, default in (("my_docs", []), ("asked", 0), ("uploads", 0), ("result", None)):
        st.session_state.setdefault(key, default)

    st.title("🔎 Audit AI Mind")
    st.markdown("Answers questions about a document **and shows its evidence**: the page, the "
                "exact quote, and whether that quote is really in the document. "
                "If the document does not say, it tells you so.")
    if CONFIG.get("repo_url"):
        st.markdown(f"[Source code and write-up on GitHub]({CONFIG['repo_url']})")

    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        st.error("No language-model key is configured. Set GEMINI_API_KEY in .env "
                 "(local) or in the app's secrets (Streamlit Cloud).")
        st.stop()

    service = get_service()
    st.session_state.my_docs = [d["doc_id"] for d in service.list_documents(st.session_state.my_docs)]
    docs = service.list_documents(service.seed_ids() + st.session_state.my_docs)
    sidebar(service, docs)

    ask_tab, how_tab, eval_tab = st.tabs(["Ask", "How it works", "Evaluation"])
    with ask_tab:
        if docs:
            tab_ask(service, docs, CONFIG["model"])
        else:
            st.info("No document is loaded. Add a PDF in the sidebar to begin.")
    with how_tab:
        tab_how(CONFIG)
    with eval_tab:
        tab_evaluation()


main()
