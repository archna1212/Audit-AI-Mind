from app.retrieve import BM25Index


def build_index(chunks, kind="bm25"):
    """Build the search index named in config.yaml: bm25, dense or hybrid."""
    bm25 = BM25Index(chunks)
    if kind == "bm25":
        return bm25
    from app.dense import DenseIndex, HybridIndex     # imported only when needed
    dense = DenseIndex(chunks)
    if kind == "dense":
        return dense
    if kind == "hybrid":
        return HybridIndex(bm25, dense)
    raise ValueError(f"unknown retriever: {kind}")
