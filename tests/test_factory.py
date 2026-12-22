import pytest

from app.factory import build_index
from app.rerank import RerankIndex
from app.retrieve import BM25Index

CHUNKS = [{"id": "d-0000", "doc_id": "d", "page": 1, "text": "total liabilities were 14,518,107"},
          {"id": "d-0001", "doc_id": "d", "page": 2, "text": "salaries and wages were 127,467,261"}]


def test_plain_bm25():
    assert isinstance(build_index(CHUNKS, "bm25"), BM25Index)


def test_rerank_wraps_the_first_stage():
    index = build_index(CHUNKS, "bm25+rerank")      # the model loads only on search
    assert isinstance(index, RerankIndex)
    assert isinstance(index.base, BM25Index)


def test_unknown_option_is_refused():
    with pytest.raises(ValueError):
        build_index(CHUNKS, "bm25+magic")
