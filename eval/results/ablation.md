Retrieval on all 23 answerable questions (170 chunks from 5 documents, including a decoy). Brackets: 95% bootstrap interval over questions.

| Method | Recall@1 | Recall@5 | MRR | MRR change vs row above |
|---|---|---|---|---|
| Keyword only (BM25) | 0.39 [0.22, 0.61] | 0.91 [0.78, 1.00] | 0.59 [0.45, 0.73] | n/a |
| Embeddings only | 0.52 [0.30, 0.74] | 0.74 [0.57, 0.91] | 0.63 [0.46, 0.79] | +0.04 [-0.12, +0.19] |
| Hybrid (rank fusion) | 0.52 [0.30, 0.74] | 0.87 [0.74, 1.00] | 0.67 [0.52, 0.81] | +0.04 [-0.04, +0.14] |
| Hybrid + re-ranker (used) | 0.61 [0.39, 0.78] | 0.91 [0.78, 1.00] | 0.71 [0.55, 0.86] | +0.04 [-0.02, +0.11] |

Re-ranked hybrid vs keyword only, MRR: +0.12 [+0.02, +0.23].

Recall@5 by question set and by question type (counts):

| Group | n | Keyword only (BM25) | Embeddings only | Hybrid (rank fusion) | Hybrid + re-ranker (used) |
|---|---|---|---|---|---|
| set: dev | 15 | 15 | 13 | 14 | 14 |
| set: held-out | 4 | 3 | 3 | 3 | 3 |
| set: audit | 4 | 3 | 1 | 3 | 4 |
| type: fact | 7 | 7 | 6 | 6 | 7 |
| type: figure | 1 | 1 | 1 | 1 | 1 |
| type: method | 2 | 2 | 2 | 2 | 2 |
| type: multi | 1 | 1 | 1 | 1 | 1 |
| type: paraphrase | 7 | 6 | 5 | 6 | 5 |
| type: table | 5 | 4 | 2 | 4 | 5 |

Rank of the evidence per question (None: not in the top 10):

| Question | Set | Type | Keyword only (BM25) | Embeddings only | Hybrid (rank fusion) | Hybrid + re-ranker (used) |
|---|---|---|---|---|---|---|
| q01 | dev | fact | 1 | 1 | 1 | 1 |
| q02 | dev | fact | 1 | 1 | 1 | 1 |
| q04 | dev | fact | 2 | 1 | 1 | 1 |
| q05 | dev | fact | 3 | None | 6 | 5 |
| q06 | dev | method | 1 | 1 | 1 | 1 |
| q07 | dev | method | 1 | 1 | 1 | 1 |
| q08 | dev | figure | 1 | 3 | 2 | 1 |
| q09 | dev | multi | 2 | 2 | 2 | 3 |
| q11 | dev | paraphrase | 2 | 1 | 1 | 1 |
| q12 | dev | paraphrase | 1 | 5 | 1 | 1 |
| q13 | dev | paraphrase | 2 | 1 | 1 | 1 |
| q14 | dev | paraphrase | 4 | 2 | 4 | 7 |
| q15 | dev | paraphrase | 1 | 1 | 1 | 1 |
| q16 | dev | fact | 3 | 1 | 1 | 1 |
| q17 | dev | table | 2 | 7 | 3 | 2 |
| h01 | held-out | fact | 1 | 1 | 1 | 1 |
| h02 | held-out | fact | 3 | 4 | 2 | 4 |
| h03 | held-out | table | 1 | 1 | 1 | 1 |
| h04 | held-out | paraphrase | None | 7 | None | None |
| a01 | audit | table | 7 | 10 | 9 | 5 |
| a02 | audit | table | 5 | 1 | 2 | 1 |
| a03 | audit | table | 4 | 8 | 3 | 2 |
| a04 | audit | paraphrase | 4 | 6 | 4 | 4 |
