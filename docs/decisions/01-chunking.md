# 01. Chunks of 250 words with 40 words of overlap, allowed to cross pages

**Chosen:** passages of about 250 words. Each starts with the last 40 words of the one
before. A passage may continue across a page break.

**Compared with:** the first version, where every passage stopped at the end of a page.

**Measurement** (development set, 15 questions, 3 papers):

| Version | Passages | Recall@5 | MRR |
|---|---|---|---|
| Stop at page breaks | 92 | 14 of 15 | 0.78 |
| Cross page breaks, 40-word overlap | 101 | 15 of 15 | 0.80 |

Two questions improved clearly: q07 moved from rank 4 to rank 1, and q09 went from not
found to rank 2. In both, the answer was a sentence split across two pages. The first
version needed neighbouring passages added to reach 15 of 15, which sent about 3 passages
per question instead of 1.5. The new version made that unnecessary.

**Not tested:** other sizes. 250 words was a reasonable first choice, not the result of
a sweep. Comparing 150, 250 and 400 words on a larger question set is a fair next step.
