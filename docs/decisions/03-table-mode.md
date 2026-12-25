# 03. Table mode, built from word positions

**Chosen:** when at least 40% of a page's lines look like table rows, the page is read in
table mode. Each row is rebuilt from the position of every word; a wide gap between words
becomes a column break (` | `). The header lines (which year, which column) are repeated
at the top of every passage from that table.

**Compared with:**
1. Reading the page as ordinary text, as for prose.
2. PyMuPDF's built-in table finder (`find_tables`).

**Measurement** (Wikimedia audited financial statements):
- With ordinary text, short table rows and column headings were dropped (lines under 5
  words were filtered out as noise). A number could not be tied to its year, so a
  question about 2025 could be answered with the 2026 figure.
- PyMuPDF's table finder garbled numbers on these pages, which is the one thing the
  project cannot accept. It was rejected after inspection.
- With table mode, the audit questions on Enterprise revenue for 2025 and salaries for
  2026 were answered from the right year's column, with verified quotes.
- The three research papers were re-processed and their passages were byte-for-byte
  identical, so table mode did not change any prose page.

**A mistake on the way:** the first header rule took too much (it included the section
title and a wrapped label). It now ends at the last line containing a column break before
the first amount. Unit tests cover both cases.

**Limit:** detection depends on the 40% threshold. Unusual layouts, or tables spread
over pages with different headings, are not tested.
