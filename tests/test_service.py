import pymupdf
import pytest

from app import service


def make_pdf(path, sentence):
    """A one-page text PDF whose content (and so its document id) depends on `sentence`."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), sentence, fontsize=10)
    page.insert_text((72, 114), "This second line makes the paragraph long enough to keep.", fontsize=10)
    doc.save(str(path))
    return path


@pytest.fixture
def svc(tmp_path, monkeypatch):
    """The service with empty folders, keyword search only, and a fake language model."""
    monkeypatch.setattr(service, "SEED_DIR", tmp_path / "seed")
    monkeypatch.setattr(service, "CHUNK_DIR", tmp_path / "chunks")
    monkeypatch.setattr(service, "NAMES_PATH", tmp_path / "names.json")
    monkeypatch.setattr(service, "TMP_DIR", tmp_path / "tmp")
    monkeypatch.setattr(service, "LOG_PATH", tmp_path / "logs" / "q.jsonl")
    monkeypatch.setitem(service.CONFIG, "retriever", "bm25")
    (tmp_path / "seed").mkdir()
    (tmp_path / "chunks").mkdir()
    seen = []

    def fake_llm(question, chunks):
        seen.append([c["doc_id"] for c in chunks])
        first = chunks[0]
        return {"answer": "an answer", "abstain": False,
                "claims": [{"text": "claim", "chunk_id": first["id"], "quote": first["text"][:25]}]}

    monkeypatch.setattr(service, "ask_llm", fake_llm)
    service._docs.clear()
    service._indexes.clear()
    service._recent.clear()
    service.seen = seen
    yield service
    service._docs.clear()
    service._indexes.clear()
    service._recent.clear()


def pdf_bytes(tmp_path, name, sentence):
    return make_pdf(tmp_path / name, sentence).read_bytes()


def test_startup_loads_the_seed_document(svc, tmp_path):
    make_pdf(tmp_path / "seed" / "Annual_Report_2026.pdf", "The warehouse in Pune stores copper wire.")
    svc.startup()
    docs = svc.list_documents()
    assert [d["name"] for d in docs] == ["Annual Report 2026"]
    assert docs[0]["seed"] is True
    assert svc.seed_ids() == [docs[0]["doc_id"]]
    svc.startup()                                   # a restart must not duplicate it
    assert len(svc.list_documents()) == 1


def test_upload_is_named_after_the_file_and_the_pdf_is_not_kept(svc, tmp_path):
    doc = svc.add_document(pdf_bytes(tmp_path, "a.pdf", "Invoices are approved by two managers."),
                           name="Q3_internal-controls.pdf")
    assert doc["name"] == "Q3 internal controls"
    assert doc["seed"] is False
    assert list((tmp_path / "tmp").glob("*")) == []            # nothing left behind


def test_a_visitor_only_searches_their_own_documents(svc, tmp_path):
    mine = svc.add_document(pdf_bytes(tmp_path, "a.pdf", "Invoices are approved by two managers."))
    theirs = svc.add_document(pdf_bytes(tmp_path, "b.pdf", "Invoices are approved by the treasurer."))
    out = svc.answer("Who approves invoices?", [mine["doc_id"]])
    assert set(svc.seen[-1]) == {mine["doc_id"]}               # the model saw only my document
    assert out["claims"][0]["verified"] is True
    assert [d["doc_id"] for d in svc.list_documents([mine["doc_id"]])] == [mine["doc_id"]]
    assert theirs["doc_id"] not in [d["doc_id"] for d in svc.list_documents([mine["doc_id"]])]


def test_unknown_document_is_refused(svc, tmp_path):
    svc.add_document(pdf_bytes(tmp_path, "a.pdf", "Invoices are approved by two managers."))
    with pytest.raises(LookupError):
        svc.answer("Who approves invoices?", ["no-such-document"])


def test_bad_uploads_are_refused(svc):
    with pytest.raises(ValueError):
        svc.add_document(b"this is not a pdf")
    with pytest.raises(ValueError):
        svc.add_document(b"%PDF" + b"0" * (svc.MAX_UPLOAD_BYTES + 1))


def test_oldest_uploads_are_removed_beyond_the_cap(svc, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "MAX_UPLOADED_DOCS", 2)
    ids = [svc.add_document(pdf_bytes(tmp_path, f"{i}.pdf", f"Report number {i} covers the audit of stock."))["doc_id"]
           for i in range(3)]
    kept = [d["doc_id"] for d in svc.list_documents()]
    assert kept == ids[1:]                                      # the first upload is gone
    assert not (tmp_path / "chunks" / f"{ids[0]}.jsonl").exists()


def test_rate_limit_protects_the_model_quota(svc, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "MAX_QUESTIONS_PER_MINUTE", 2)
    doc = svc.add_document(pdf_bytes(tmp_path, "a.pdf", "Invoices are approved by two managers."))
    svc.answer("Who approves invoices?", [doc["doc_id"]])
    svc.answer("Who approves invoices?", [doc["doc_id"]])
    with pytest.raises(service.Busy):
        svc.answer("Who approves invoices?", [doc["doc_id"]])
    assert len(svc.seen) == 2                                   # the third never reached the model
