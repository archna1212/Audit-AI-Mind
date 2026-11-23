import re
from difflib import SequenceMatcher


def norm(text):
    return re.sub(r"\s+", " ", text.lower()).strip()


def match_score(q, t, min_ratio=0.9):
    """Return (found, score) for one normalised fragment q inside normalised text t."""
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


def quote_parts(quote):
    """Split a quote at '...' or an ellipsis character; keep fragments of 8+ characters."""
    parts = [p.strip() for p in re.split(r"\.\.\.|\u2026", quote)]
    parts = [p for p in parts if len(p) >= 8]
    return parts or [quote.strip()]


def quote_in_chunk(quote, chunk_text, min_ratio=0.9):
    t = norm(chunk_text)
    results = [match_score(norm(p), t, min_ratio) for p in quote_parts(quote)]
    return all(ok for ok, _ in results), min(score for _, score in results)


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
