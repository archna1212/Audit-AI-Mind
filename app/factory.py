from app.retrieve import BM25Index


def build_index(chunks, kind="bm25"):
    """Build the search index named in config.yaml: bm25, dense or hybrid,
    optionally followed by "+rerank" (e.g. "hybrid+rerank") for a second stage."""
    base_kind, _, extra = kind.partition("+")
    if extra not in ("", "rerank"):
        raise ValueError(f"unknown retriever option: {extra}")

    bm25 = BM25Index(chunks)
    if base_kind == "bm25":
        index = bm25
    else:
        from app.dense import DenseIndex, HybridIndex     # imported only when needed
        dense = DenseIndex(chunks)
        if base_kind == "dense":
            index = dense
        elif base_kind == "hybrid":
            index = HybridIndex(bm25, dense)
        else:
            raise ValueError(f"unknown retriever: {kind}")

    if extra == "rerank":
        from app.rerank import RerankIndex
        index = RerankIndex(index)
    return index
