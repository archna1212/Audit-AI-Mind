import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi


def load_chunks(chunk_dir="data/chunks"):
    """Load every chunk from every .jsonl file in the folder."""
    chunks = []
    for f in sorted(Path(chunk_dir).glob("*.jsonl")):
        with open(f, encoding="utf-8") as fh:
            chunks.extend(json.loads(line) for line in fh)
    return chunks


def tokenize(text):
    """Lowercase and split into word tokens."""
    return re.findall(r"\w+", text.lower())


class BM25Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])

    def search(self, query, k=5):
        """Return the top-k (chunk, score) pairs for the query."""
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [(self.chunks[i], float(scores[i])) for i in ranked]


def expand_with_neighbors(top_chunks, all_chunks, window=1):
    """Return the retrieved chunks plus `window` neighbours on each side
    (same document only), without duplicates, in reading order."""
    position = {c["id"]: i for i, c in enumerate(all_chunks)}
    keep = set()
    for c in top_chunks:
        i = position[c["id"]]
        for j in range(i - window, i + window + 1):
            if 0 <= j < len(all_chunks) and all_chunks[j]["doc_id"] == c["doc_id"]:
                keep.add(j)
    return [all_chunks[j] for j in sorted(keep)]