"""Second-stage ranking: a cross-encoder reads the question and each candidate chunk
together and scores how well the chunk answers the question."""
from sentence_transformers import CrossEncoder

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

_models = {}


def get_model(name=MODEL_NAME):
    """Load the cross-encoder once (it is downloaded the first time)."""
    if name not in _models:
        _models[name] = CrossEncoder(name)
    return _models[name]


class RerankIndex:
    """Take `pool` candidates from a first-stage index and re-order them."""

    def __init__(self, base, pool=20, model_name=MODEL_NAME):
        self.base, self.pool, self.model_name = base, pool, model_name

    def search(self, query, k=5):
        candidates = [c for c, _ in self.base.search(query, k=self.pool)]
        if not candidates:
            return []
        scores = get_model(self.model_name).predict([(query, c["text"]) for c in candidates])
        order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)[:k]
        return [(candidates[i], float(scores[i])) for i in order]
