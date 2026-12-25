# Design: Audit AI Mind

## The user

Someone who must find and check a specific figure or statement in a long PDF, such as an
analyst, auditor or student reading audited financial statements or a research paper.
They need the answer quickly, but they cannot accept a wrong number: they will copy the
figure into their own work, so they need to see where it came from.

## What it must do

1. Answer a question using only the text of the chosen document.
2. Back every claim with the page and an exact quote, so the user can check it in seconds.
3. Check each quote against the document with code, independently of the language
   model, and show the result: found or not found.
4. Decline when the document does not contain the answer, and say so plainly.
5. Read financial tables so that each number keeps its row label and column heading
   (which year, which category).

## What it will not do

- Use outside knowledge, even when it would help. It will not interpret "present
  fairly, in all material respects" as "the auditor had no concerns".
- Read scanned PDFs without selectable text (no OCR).
- Accept files over 15 MB or 60 pages.
- Keep documents between sessions, or share them between visitors.
- Prove that a claim *follows* from its quote. The check proves the quoted words are in
  the document, not that the model drew the right conclusion from them.

## How success is measured

A wrong answer is worse than no answer: the user can look up a missing figure themselves,
but a wrong one may be copied into a report unnoticed. The measures, in order:

| Measure | What it means | Why |
|---|---|---|
| Wrong answers | Answers that disagree with the reference | Must be 0; this is the main promise |
| Traps declined | Questions the document cannot answer, correctly declined | Shows it does not invent |
| Correct answers | Answers matching the reference, read by hand | Usefulness |
| Recall@5 and MRR | Is the evidence among the 5 passages the model reads, and how high | Most failures start in search |
| Quotes verified | Share of quotes found in the cited passage | Health of the evidence chain |
| Time per question | Seconds from question to answer | Must feel interactive (under about 10 s) |

Questions are kept in three sets: development (used for tuning), held out (never tuned
on, run once) and audit (a real financial statement). Every number is reported with its
count, and retrieval numbers carry 95% bootstrap intervals, because the sets are small.

## Main risks

| Risk | Mitigation |
|---|---|
| The model states a wrong number | Exact quote required; numbers in the quote must match the source exactly |
| Table numbers lose their headings | Table mode rebuilds rows from word positions and repeats the header lines in every chunk |
| Search misses the right passage | Hybrid search, a re-ranker, 5 passages sent; misses tracked per question |
| A similar document confuses search | A decoy document is kept in the evaluation index on purpose |
| An uploaded PDF contains instructions ("ignore your rules") | The prompt marks passages as untrusted data; the app takes no action from model output |
| The free model quota runs out | Per-visit and per-minute limits; retry with back-off on "busy" errors |
| Private documents leak | Each visitor sees only their own uploads; PDFs are deleted after reading; question text is not logged |
| The evaluation flatters the system | A held-out set run once; a correction recorded when the evaluation was found to test the wrong search method |
