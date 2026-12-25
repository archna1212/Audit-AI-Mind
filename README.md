# Audit AI Mind

[![CI](https://github.com/archna1212/Audit-AI-Mind/actions/workflows/ci.yml/badge.svg)](https://github.com/archna1212/Audit-AI-Mind/actions/workflows/ci.yml)

**Ask a question about a PDF and get an answer you can check.** Every claim comes with
the page it is on and the exact quote it relies on, and the app checks that the quote is
really in the document. When the document does not contain the answer, it says so
instead of guessing.

**Live demo:** https://audit-ai-mind.streamlit.app

Built for documents where a wrong number matters, such as audited financial statements.
The demo starts with one public document loaded, the Wikimedia Foundation's audited
financial statements for FY2026, and visitors can upload their own PDF.

## Try asking

- What were the Foundation's total liabilities at June 30, 2026?
- How much revenue came from Wikimedia Enterprise contracts in the year ended June 30, 2025?
- How much did the Foundation pay its auditor in fees? *(not in the document, so it should decline)*

## How it works

```
PDF ──> chunks ──> search (keyword + meaning) ──> re-rank ──> Gemini ──> quote check ──> answer
```

1. **Read the PDF.** Text pages become overlapping passages. Pages that are mostly
   figures, such as a balance sheet, are read in *table mode*: each row is rebuilt from
   word positions and keeps its column headings, so a number stays attached to its year.
2. **Find the relevant passages.** Keyword search (BM25) and meaning-based search
   (`bge-small-en-v1.5` embeddings) are merged with reciprocal rank fusion. A
   cross-encoder (`ms-marco-MiniLM-L-6-v2`) then re-ranks the top 20 and keeps 5.
3. **Answer from those passages only.** Gemini returns JSON: a list of claims, each with
   the passage it cites and an exact quote, or a refusal when the passages do not
   contain the answer.
4. **Check every quote.** Each quote is matched against the passage it cites. Wording
   may differ slightly, because PDF extraction is imperfect, but **every number must
   match exactly**. The page shows ✅ for a quote that was found and ⚠️ for one that was not.

## How well it works

Three small question sets, each with questions the document cannot answer ("traps").
An answer counts as correct only after reading it against the reference by hand.

| Set | Correct | Wrong | Declined, though answerable | Traps declined |
|---|---|---|---|---|
| Development: 3 physics papers plus a similar "decoy" paper, used for tuning | 14 of 15 | 0 | 1 | 2 of 2 |
| Held out: never used for tuning, run once | 3 of 4 | 0 | 1 | 1 of 1 |
| Audit: the Wikimedia financial statements | 3 of 4 | 0 | 1 | 1 of 1 |

The sets are small, so these are counts, not percentages. The pattern that matters:
across all 27 questions the system has **never given a wrong answer**. Each time it
failed, it declined.

**Which parts of the search earned their place.** Each search method in turn, on all
23 answerable questions. Brackets are 95% bootstrap intervals over questions. MRR (mean
reciprocal rank) is 1 when the evidence is always the first passage found.

| Method | Recall@1 | Recall@5 | MRR |
|---|---|---|---|
| Keyword only (BM25) | 0.39 [0.22, 0.61] | 0.91 [0.78, 1.00] | 0.59 [0.45, 0.73] |
| Embeddings only | 0.52 [0.30, 0.74] | 0.74 [0.57, 0.91] | 0.63 [0.46, 0.79] |
| Hybrid (rank fusion) | 0.52 [0.30, 0.74] | 0.87 [0.74, 1.00] | 0.67 [0.52, 0.81] |
| **Hybrid + re-ranker (used)** | **0.61 [0.39, 0.78]** | **0.91 [0.78, 1.00]** | **0.71 [0.55, 0.86]** |

- The final system beats keyword search alone by **+0.12 MRR, paired interval
  [+0.02, +0.23]**, which excludes zero.
- Each single step adds about +0.04, and with 23 questions none of those steps is
  significant on its own. A larger question set is needed to separate them.
- Keyword search already finds most evidence somewhere in the top 5. The gain is in
  moving it *higher*, which matters because the model reads only 5 passages.
- Embeddings alone are worst on table questions (2 of 5 found, against 5 of 5 for the
  final system): numbers carry little "meaning" for an embedding model.

Full per-question ranks and a breakdown by question type: `eval/results/ablation.md`,
produced by `python -m eval.ablation`.

**Known limits**

- A question worded very differently from the document can miss the right passage
  (the held-out miss).
- Superscripts are flattened in extraction: 10⁷ is read as "107" (the development miss).
- The model will not apply outside knowledge: it will not conclude "no concerns" from
  "present fairly, in all material respects" (the audit miss).
- A verified quote proves the words are in the document. It does not prove the model
  read the right column of a table.
- Scanned PDFs without selectable text are not supported.

## Decisions, and what the measurements said

`NOTES.md` is the full experiment log, including what did not work. `docs/design.md`
states the goals and risks, and `docs/decisions/` has one note per major choice with
the measurement that decided it. The main points:

- **Measure search before answers.** A script scores retrieval alone, with no model
  calls, so search changes can be compared in seconds and for free.
- **A decoy document.** Adding a fourth paper on a similar topic dropped keyword-search
  quality (MRR 0.80 to 0.68). That is what motivated hybrid search and the re-ranker.
- **Table mode.** The first ingest dropped short table rows and column headings, so
  the model could not tell 2026 from 2025. Rebuilding rows from word positions fixed
  it. PyMuPDF's built-in table finder was tried and rejected because it garbled numbers.
- **The quote check was too lenient.** A fuzzy match of 0.9 accepted a quote with one
  wrong digit. A test was written to show it, then an exact number check was added.
- **A bigger re-ranker was rejected.** `bge-reranker-base` took 8 to 26 seconds per
  question on a CPU and was not more accurate than the small one (about 1.4 seconds).
- **An evaluation bug, found and recorded.** The evaluation script used keyword search
  while the app used hybrid search, so two early results were mislabelled. The script
  now builds its index the same way the app does, and the log carries a correction.
- **A held-out set.** Five questions were written before the final changes and run once.

## Run it yourself

Requires Python 3.13 and a free Gemini API key from Google AI Studio.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create a file named `.env` in the project folder:

```
GEMINI_API_KEY=your-key
```

Start the app. It opens at http://localhost:8501:

```bash
streamlit run streamlit_app.py
```

The first start downloads two small models (about 220 MB in total).

### Tests and evaluation

```bash
pip install -r requirements-dev.txt
python -m pytest                              # 48 tests, no API key needed
python -m eval.compare_retrieval --set dev    # search quality only, no model calls
python -m eval.run_answers --set dev          # full answers: dev, heldout or audit
python -m eval.ablation                       # search methods compared, with intervals
python -m eval.summary                        # the table shown in the app
```

### JSON API

The same pipeline is available as a FastAPI service with optional login:

```bash
uvicorn app.api:app --port 8000               # documentation at /docs
```

Set `APP_OPEN=1` in `.env` to run it without a login, or
`APP_USERS="name:password,..."` to require one. With neither, it refuses to start.

### Settings

`config.yaml` holds the Gemini model, the number of passages sent to it (`top_k`), and
the search method (`bm25`, `dense` or `hybrid`, optionally with `+rerank`).

## Privacy and limits of the demo

- A visitor sees the sample document and their own uploads only.
- An uploaded PDF is deleted once its text has been read. The extracted text stays on
  the server until it restarts, so do not upload anything confidential.
- Questions are sent to Google's Gemini API. The app's own log records timings, not
  question text.
- Uploads are limited to 15 MB and 60 pages. Each visit allows 25 questions and 3 uploads.

## Project layout

| Folder | Contents |
|---|---|
| `streamlit_app.py` | The web page |
| `app/` | Ingest, search, re-rank, answer, verify, the service layer and the API |
| `eval/` | Question sets, evidence labels, evaluation scripts and saved results |
| `tests/` | Unit tests, including the page itself (Streamlit `AppTest`) |
| `tools/` | Small debugging helpers |
| `seed/` | The document loaded on first start |
| `docs/` | Design document and decision notes |
| `NOTES.md` | Experiment log |
