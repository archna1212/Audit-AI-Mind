import hashlib
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
CACHE_DIR = Path("data/embeddings")

_model = None


def get_model():
    """Load the embedding model once (it is downloaded the first time)."""
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _cache_key(chunks):
    h = hashlib.sha256()
    h.update(MODEL_NAME.encode())
    for c in chunks:
        h.update(c["id"].encode())
        h.update(c["text"].encode("utf-8"))
    return h.hexdigest()[:16]


def embed_chunks(chunks):
    """One unit-length vector per chunk, in the order given. Vectors are cached on disk
    per document, so adding a document embeds only the new one."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    by_doc = {}
    for i, c in enumerate(chunks):
        by_doc.setdefault(c["doc_id"], []).append(i)
    vectors = [None] * len(chunks)
    for positions in by_doc.values():
        group = [chunks[i] for i in positions]
        path = CACHE_DIR / f"{_cache_key(group)}.npy"
        if path.exists():
            vecs = np.load(path)                  # reuse vectors computed earlier
        else:
            vecs = get_model().encode([c["text"] for c in group], batch_size=16,
                                      normalize_embeddings=True, show_progress_bar=False)
            np.save(path, vecs)
        for i, v in zip(positions, vecs):
            vectors[i] = v
    return np.vstack(vectors)


class DenseIndex:
    """Meaning-based search: one vector per chunk, compare by cosine similarity."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.vectors = embed_chunks(chunks)

    def search(self, query, k=5):
        q = get_model().encode([query], normalize_embeddings=True)[0]
        scores = self.vectors @ q                 # cosine similarity (vectors have length 1)
        order = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in order]


def rrf_fuse(rank_lists, k=60, top=10):
    """Reciprocal rank fusion: each list gives 1/(k+rank) points to a chunk."""
    score, obj = {}, {}
    for lst in rank_lists:
        for rank, chunk in enumerate(lst, start=1):
            score[chunk["id"]] = score.get(chunk["id"], 0.0) + 1.0 / (k + rank)
            obj[chunk["id"]] = chunk
    ordered = sorted(score, key=score.get, reverse=True)[:top]
    return [(obj[i], score[i]) for i in ordered]


class HybridIndex:
    """BM25 plus dense search, merged with reciprocal rank fusion."""

    def __init__(self, bm25, dense, pool=20):
        self.bm25, self.dense, self.pool = bm25, dense, pool

    def search(self, query, k=5):
        a = [c for c, _ in self.bm25.search(query, k=self.pool)]
        b = [c for c, _ in self.dense.search(query, k=self.pool)]
        return rrf_fuse([a, b], top=k)
