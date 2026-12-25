"""Retrieval metrics and bootstrap confidence intervals.

Every function takes a list of ranks, one per question: the position (1 = first) of the
first retrieved chunk holding that question's evidence, or None if it was not found.
"""
import random


def _norm(text):
    return " ".join(text.lower().split())


def _holds(chunk, group, doc_id):
    """True if the chunk is from the right document and contains any phrasing in group."""
    return chunk["doc_id"] == doc_id and any(_norm(s) in _norm(chunk["text"]) for s in group)


def first_rank(results, groups, doc_id):
    """Smallest k such that the top k chunks together hold every evidence group, or None.
    A question needing two facts has two groups; each group lists accepted phrasings."""
    for k in range(1, len(results) + 1):
        top = results[:k]
        if all(any(_holds(c, g, doc_id) for c in top) for g in groups):
            return k
    return None


def recall_at_k(ranks, k):
    """Share of questions whose evidence is in the top k."""
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def mrr(ranks):
    """Mean reciprocal rank: 1/rank averaged over questions, 0 when not found."""
    return sum(1 / r for r in ranks if r is not None) / len(ranks)


def _resamples(n, n_boot, seed):
    """Yield n_boot lists of n question indices, drawn with replacement."""
    rng = random.Random(seed)
    for _ in range(n_boot):
        yield [rng.randrange(n) for _ in range(n)]


def _percentiles(values, level):
    values = sorted(values)
    tail = (1 - level) / 2
    low = values[int(tail * (len(values) - 1))]
    high = values[int((1 - tail) * (len(values) - 1))]
    return low, high


def bootstrap_ci(ranks, metric, n_boot=10000, level=0.95, seed=0):
    """Percentile bootstrap interval for metric(ranks), resampling questions."""
    stats = [metric([ranks[i] for i in idx]) for idx in _resamples(len(ranks), n_boot, seed)]
    return _percentiles(stats, level)


def paired_bootstrap_diff(ranks_a, ranks_b, metric, n_boot=10000, level=0.95, seed=0):
    """Difference metric(a) - metric(b) on the same questions, with a paired interval:
    each resample draws the same questions for both systems, so question difficulty
    cancels out. If the interval excludes 0, the difference is unlikely to be noise."""
    assert len(ranks_a) == len(ranks_b)
    diff = metric(ranks_a) - metric(ranks_b)
    stats = [metric([ranks_a[i] for i in idx]) - metric([ranks_b[i] for i in idx])
             for idx in _resamples(len(ranks_a), n_boot, seed)]
    low, high = _percentiles(stats, level)
    return diff, low, high
