"""The Gradio web page. It calls the service functions directly (no HTTP hop),
and is mounted inside the FastAPI app in app/api.py, so everything runs as one program."""
import logging

import gradio as gr

from app import service

log = logging.getLogger("audit")

BUSY_WORDS = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")


def label_of(d):
    return d["preview"][:55].strip() + "..."


def choices_now():
    return [("All documents", "")] + [(label_of(d), d["doc_id"]) for d in service.list_documents()]


def refresh_documents():
    """Run each time the page opens, so documents uploaded by others appear."""
    return gr.Dropdown(choices=choices_now(), value="")


def format_answer(data):
    names = {d["doc_id"]: label_of(d) for d in service.list_documents()}
    lines = ["### Answer", "", data["answer"], ""]
    if data["abstained"] and not data["claims"]:
        lines += ["*No related passages were found in the selected documents.*", ""]
    if data["claims"]:
        if data["abstained"]:
            lines += ["### Related passages (they do not fully answer the question)", ""]
        else:
            lines += ["### Sources", ""]
        for c in data["claims"]:
            doc = names.get((c.get("chunk_id") or "").split("-")[0], "unknown document")
            mark = "✅ verified" if c["verified"] else "⚠️ NOT verified in the source text"
            quote = (c.get("quote") or "").replace("\n", " ")
            lines += ["- **" + doc + "**, page " + str(c.get("page")) + " (" + mark + ")",
                      "  > " + quote, ""]
    lines.append("*Answered in " + format(data["latency_ms"] / 1000.0, ".1f") + " s*")
    return "\n".join(lines)


def ask(question, doc_id):
    question = (question or "").strip()
    if len(question) < 3:
        return "Please type a question (at least 3 characters)."
    try:
        data = service.answer(question, doc_id or None)
    except (ValueError, LookupError) as e:          # bad input, no documents, unknown document
        return "**Sorry:** " + str(e)
    except Exception as e:
        log.exception("question failed")
        if any(k in str(e) for k in BUSY_WORDS):
            return "**The language-model service is busy or over its free limit.** Try again in a minute."
        return "**Something went wrong.** Please try again; if it keeps happening, tell the owner."
    return format_answer(data)


def upload(path):
    path = getattr(path, "name", path)
    if not path:
        return "Choose a PDF first.", gr.Dropdown(choices=choices_now(), value="")
    try:
        with open(path, "rb") as f:
            d = service.add_document(f.read(service.MAX_UPLOAD_BYTES + 1))
    except ValueError as e:                          # too large, not a PDF, scanned, too many pages
        return "**Upload failed:** " + str(e), gr.Dropdown(choices=choices_now(), value="")
    msg = "Added: " + str(d["chunks"]) + " chunks from " + str(d["pages"]) + " pages."
    return msg, gr.Dropdown(choices=choices_now(), value=d["doc_id"])


def build_ui():
    with gr.Blocks(title="Audit AI Mind") as demo:
        gr.Markdown("# Audit AI Mind\nAsk a question about a document. Every answer shows the page "
                    "and the exact quote it relies on, and whether that quote was found in the "
                    "source text.\n\n*Uploaded documents are visible to everyone using this app, "
                    "so do not upload anything private.*")
        with gr.Row():
            with gr.Column(scale=1):
                doc = gr.Dropdown(label="Search in", choices=[("All documents", "")], value="")
                file = gr.File(label="Add a document (PDF)", file_types=[".pdf"])
                add_btn = gr.Button("Add document")
                status = gr.Markdown()
            with gr.Column(scale=2):
                q = gr.Textbox(label="Your question", lines=2,
                               placeholder="For example: What were total liabilities at year end?")
                ask_btn = gr.Button("Ask", variant="primary")
                out = gr.Markdown()
        ask_btn.click(ask, inputs=[q, doc], outputs=out)
        add_btn.click(upload, inputs=file, outputs=[status, doc])
        demo.load(refresh_documents, outputs=doc)
    return demo
