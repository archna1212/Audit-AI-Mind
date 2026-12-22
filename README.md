---
title: Audit AI Mind
emoji: 🔎
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# Audit AI Mind

Ask questions about a PDF, such as an audited financial statement, and get an answer
that **shows its evidence**: the page, the exact quote it relies on, and whether that
quote was found in the document. If the document does not contain the answer, it
says so instead of guessing.

The app starts with one public document loaded: the Wikimedia Foundation's audited
consolidated financial statements for FY2026. You can upload your own PDF (up to
15 MB and 60 pages, with selectable text).

> **Uploads are shared.** Every user sees every uploaded document, and uploads are
> cleared when the app restarts. Do not upload anything private.

## Try asking

- What were the Foundation's total liabilities at June 30, 2026?
- How much revenue came from Wikimedia Enterprise contracts in the year ended June 30, 2025?
- How much did the Foundation pay its auditor in fees? *(not in the document, so it should decline)*

## How it works

1. **Read the PDF.** Text pages become paragraphs. Pages that are mostly figures, such
   as financial statements, are read in *table mode*: each row is rebuilt from word
   positions and keeps its column headings (which year, which column).
2. **Find the relevant passages.** Keyword search (BM25) and meaning-based search
   (`bge-small-en-v1.5` embeddings) are merged, then a cross-encoder
   (`ms-marco-MiniLM-L-6-v2`) re-ranks the top 20 and keeps the best 5.
3. **Answer from those passages only.** Gemini answers in JSON, citing a passage and an
   exact quote for every claim, or declines when the passages do not contain the answer.
4. **Check every quote.** Each quote is matched against the passage it cites. Wording may
   differ slightly (PDF extraction glitches), but **every number must match exactly**.
   Answers show ✅ for a verified quote and ⚠️ for one that was not found.

## How well it works

Measured on three question sets, counting a question as correct only when the answer
matches the reference:

| Set | Correct | Declined, though answerable | Declined correctly (not in document) | Wrong answers |
|---|---|---|---|---|
| Development (15 + 2, used for tuning) | 14 of 15 | 1 | 2 of 2 | 0 |
| Held out (4 + 1, never tuned on) | 3 of 4 | 1 | 1 of 1 | 0 |
| Audit document (4 + 1) | 3 of 4 | 1 | 1 of 1 | 0 |

The sets are small, so read these as counts, not percentages. When the system has been
wrong so far, it has declined rather than given a wrong answer.

**Known limits.** A question worded very differently from the document can miss the
right passage. Superscripts are flattened (10⁷ is read as "107"). The model will not
interpret audit language with outside knowledge: it will not conclude "no concerns" from
"present fairly, in all material respects". A verified quote proves the words are in the
document, not that the model read the right column.

## Run it on your own computer

Requires Python 3.13.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create a file named `.env` in the project folder:

```
GEMINI_API_KEY=your-key-from-google-ai-studio
APP_OPEN=1
```

Then start the app and open http://127.0.0.1:7860:

```bash
uvicorn app.api:app --port 7860
```

### Settings

| Where | Setting | Meaning |
|---|---|---|
| `.env` or host secrets | `GEMINI_API_KEY` | Key for the language model (required) |
| `.env` or host secrets | `APP_OPEN=1` | Run without a login |
| `.env` or host secrets | `APP_USERS="name:password,..."` | Require a login (page and API). With neither this nor `APP_OPEN`, the app refuses to start. |
| `config.yaml` | `model`, `top_k`, `retriever` | Gemini model, passages sent to it, search method (`bm25`, `dense`, `hybrid`, optionally `+rerank`) |

The JSON API is documented at `/docs` (`POST /query`, `GET` and `POST /documents`, `GET /health`).

## For developers

```bash
pip install -r requirements-dev.txt
python -m pytest                              # unit tests
python -m eval.compare_retrieval --set dev    # search quality only, no model calls
python -m eval.run_answers --set dev          # full answers: dev, heldout or audit
```

`NOTES.md` records every experiment and result, including the ones that did not help.

| Folder | Contents |
|---|---|
| `app/` | Ingest, search, answer, verify, the API and the web page |
| `eval/` | Question sets, evidence, evaluation scripts and past results |
| `tests/` | Unit tests |
| `tools/` | Debug helpers and `deploy.py` (publish to a Hugging Face Space) |
| `seed/` | Documents loaded on first start |
