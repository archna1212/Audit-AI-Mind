import requests
import gradio as gr

API = "http://127.0.0.1:8000"


def get_docs():
    try:
        return requests.get(API + "/documents", timeout=10).json()
    except Exception:
        return []


def label_of(d):
    return d["preview"][:55].strip() + "..."


def choices_now():
    return [("All papers", "")] + [(label_of(d), d["doc_id"]) for d in get_docs()]


def error_text(r):
    try:
        return r.json().get("detail", r.text)
    except Exception:
        return r.text


def ask(question, doc_id):
    question = (question or "").strip()
    if len(question) < 3:
        return "Please type a question (at least 3 characters)."
    body = {"question": question}
    if doc_id:
        body["doc_id"] = doc_id
    try:
        r = requests.post(API + "/query", json=body, timeout=90)
    except requests.exceptions.RequestException:
        return "Could not reach the server. Is it running on port 8000?"
    if r.status_code != 200:
        return "**Error " + str(r.status_code) + ":** " + str(error_text(r))
    data = r.json()
    names = {d["doc_id"]: label_of(d) for d in get_docs()}
    lines = ["### Answer", "", data["answer"], ""]
    if data["abstained"] and not data["claims"]:
        lines += ["*No related passages were found in the selected papers.*", ""]
    if data["claims"]:
        if data["abstained"]:
            lines += ["### Related passages (they do not fully answer the question)", ""]
        else:
            lines += ["### Sources", ""]
        for c in data["claims"]:
            paper = names.get((c.get("chunk_id") or "").split("-")[0], "unknown paper")
            mark = "\u2705 verified" if c["verified"] else "\u26a0\ufe0f NOT verified in the source text"
            quote = (c.get("quote") or "").replace("\n", " ")
            lines += ["- **" + paper + "**, page " + str(c.get("page")) + " (" + mark + ")",
                      "  > " + quote, ""]
    lines.append("*Answered in " + format(data["latency_ms"] / 1000.0, ".1f") + " s*")
    return "\n".join(lines)


def upload(path):
    path = getattr(path, "name", path)
    if not path:
        return "Choose a PDF first.", gr.Dropdown(choices=choices_now(), value="")
    try:
        with open(path, "rb") as f:
            r = requests.post(API + "/documents",
                              files={"file": ("paper.pdf", f, "application/pdf")}, timeout=300)
    except requests.exceptions.RequestException:
        return "Could not reach the server.", gr.Dropdown(choices=choices_now(), value="")
    if r.status_code != 200:
        return ("**Upload failed (" + str(r.status_code) + "):** " + str(error_text(r)),
                gr.Dropdown(choices=choices_now(), value=""))
    d = r.json()
    msg = "Added: " + str(d["chunks"]) + " chunks from " + str(d["pages"]) + " pages."
    return msg, gr.Dropdown(choices=choices_now(), value=d["doc_id"])


with gr.Blocks(title="Audit AI Mind") as demo:
    gr.Markdown("# Audit AI Mind\nAsk a question about a research paper. Every answer shows the page "
                "and the exact quote it relies on, and whether that quote was found in the source text.")
    with gr.Row():
        with gr.Column(scale=1):
            doc = gr.Dropdown(label="Search in", choices=choices_now(), value="")
            file = gr.File(label="Add a paper (PDF)", file_types=[".pdf"])
            add_btn = gr.Button("Add paper")
            status = gr.Markdown()
        with gr.Column(scale=2):
            q = gr.Textbox(label="Your question", lines=2,
                           placeholder="For example: How many jets does the dataset contain?")
            ask_btn = gr.Button("Ask", variant="primary")
            out = gr.Markdown()
    ask_btn.click(ask, inputs=[q, doc], outputs=out)
    add_btn.click(upload, inputs=file, outputs=[status, doc])

demo.launch()
