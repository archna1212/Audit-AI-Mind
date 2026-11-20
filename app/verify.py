import re
from difflib import SequenceMatcher


def norm(text):
    return re.sub(r"\s+", " ", text.lower()).strip()


def quote_in_chunk(quote, chunk_text, min_ratio=0.9):
    """Return (found, score). Exact match first, then a fuzzy sliding-window match."""
    q, t = norm(quote), norm(chunk_text)
    if not q:
        return False, 0.0
    if q in t:
        return True, 1.0
    n = len(q)
    step = max(1, n // 4)
    best = 0.0
    for i in range(0, max(1, len(t) - n + 1), step):
        best = max(best, SequenceMatcher(None, q, t[i:i + n]).ratio())
    return best >= min_ratio, best


def verify(result, chunks):
    """Check every claim's quote against the chunk it cites."""
    by_id = {c["id"]: c for c in chunks}
    report = []
    for claim in result.get("claims", []):
        c = by_id.get(claim.get("chunk_id"))
        if c is None:
            report.append({"claim": claim, "ok": False, "score": 0.0, "page": None})
            continue
        ok, score = quote_in_chunk(claim.get("quote", ""), c["text"])
        report.append({"claim": claim, "ok": ok, "score": round(score, 2), "page": c["page"]})
    return report
