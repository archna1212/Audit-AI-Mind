# 04. Quotes may differ slightly in wording, never in numbers

**Chosen:** a quote is accepted if it is at least 90% similar to some part of the cited
passage, **and** every number in the quote appears in that passage exactly.

**Compared with:**
1. Exact matching only.
2. Fuzzy matching only (the first version).

**Why not exact matching:** PDF extraction changes text slightly (spacing, hyphens,
special characters), and the model sometimes tidies these up. Exact matching would reject
honest quotes. On the development set, 25 of 26 quotes passed the fuzzy check; the one
rejection was a formula with brackets dropped (`D^(-γ)`, similarity 0.78), which was a
correct rejection.

**Why not fuzzy matching alone:** a unit test showed that "trained for 900K steps on
**16** GPUs" was accepted against a source saying "**12** GPUs", because the two are 95%
similar. In a financial document one wrong digit is the worst possible error, and a
fuzzy score cannot see it.

**Measurement:** the test was written first and failed. After the number check was added
it passed, and on the next full run 28 of 28 quotes on the development set were verified,
so the new rule rejected no honest quote.

**Limit:** the check proves the numbers are in the passage, not that they belong to the
right row or column. A quote taken from the wrong year's column of a table would pass.
