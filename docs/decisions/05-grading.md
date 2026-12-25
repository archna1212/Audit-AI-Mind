# 05. Answers graded by hand, not by a judge model

**Chosen:** every answer in every evaluation run was read against its reference answer
by hand and marked correct, wrong or declined. The marks are stored in
`eval/reviews.json`.

**Compared with:** a "judge" language model that grades answers automatically, as
libraries such as Ragas do.

**Reasoning:**
- With 27 questions, grading by hand takes about 20 minutes per run and is more reliable
  than any judge.
- A judge model is itself an unchecked system. Using one properly means grading a sample
  by hand anyway, to measure how often the judge agrees with a person. At this size, that
  sample would be the whole set.
- What a judge adds is speed at scale. It becomes worth it once the question set grows
  to around 100 or more, or once answers must be graded on every code change.

**Measurement:** the hand review of the 2026-12-22 runs gave development 14 correct,
held out 3, audit 3, and 0 wrong. One answer (h03) was marked correct although it
omitted a unit; that judgement is recorded.

**What would change this:** the planned larger question set. At that point a judge model
from a different provider than the answering model will be added, and calibrated against
40 hand-graded answers, with the agreement rate reported.
