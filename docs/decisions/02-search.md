# 02. Hybrid search plus a small re-ranker

**Chosen:** keyword search (BM25) and embedding search (`bge-small-en-v1.5`), merged with
reciprocal rank fusion. A small cross-encoder (`ms-marco-MiniLM-L-6-v2`) then re-orders
the top 20, and the best 5 are sent to the model.

**Compared with:** each search alone; hybrid without a re-ranker; a larger re-ranker
(`bge-reranker-base`).

**Why hybrid was tried.** Adding a fourth paper on a similar topic (a decoy) dropped
keyword-search MRR on the development set from 0.80 to 0.68. Keyword search ranks by
shared words, and similar papers share most of them.

**Measurement** (all 23 answerable questions; 95% bootstrap intervals):

| Method | Recall@5 | MRR |
|---|---|---|
| Keyword only | 0.91 | 0.59 [0.45, 0.73] |
| Embeddings only | 0.74 | 0.63 [0.46, 0.79] |
| Hybrid | 0.87 | 0.67 [0.52, 0.81] |
| Hybrid + small re-ranker | 0.91 | 0.71 [0.55, 0.86] |

- The final system beats keyword search alone by +0.12 MRR (paired interval +0.02 to
  +0.23). Each single step adds about +0.04, which is within noise at this size.
- Embeddings alone found only 2 of 5 table questions; the final system found 5 of 5.
- In the end-to-end test, re-ranking with 5 passages instead of 3 turned the audit
  question on total liabilities from declined to correct.
- The larger re-ranker took 8 to 26 seconds per question on a CPU and was not more
  accurate. The small one adds about 1.4 seconds. The larger one was rejected.

**Cost of the choice:** the re-ranker once made things worse (q14: rank 4 to 7). With 23
questions it cannot be shown to help on its own; it was kept because the whole pipeline
is significantly better and the cost is small.
