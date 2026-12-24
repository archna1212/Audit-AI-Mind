"""Run the real Streamlit page against a fake service: no API key, no models."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app import service

SCRIPT = str(Path(__file__).resolve().parent.parent / "streamlit_app.py")
DOC = {"doc_id": "d1", "name": "Sample Audit Report", "chunks": 3, "pages": 9, "seed": True}


def result(**changes):
    data = {
        "answer": "Total liabilities were $14,518,107 against $14,643,916 a year earlier.",
        "abstained": False,
        "claims": [{"text": "Total liabilities", "quote": "Total Liabilities | 14,518,107 | 14,643,916",
                    "chunk_id": "d1-0005", "page": 7, "document": "Sample Audit Report", "verified": True}],
        "unverified_claims": 0,
        "retrieved": [{"chunk_id": "d1-0005", "document": "Sample Audit Report", "page": 7,
                       "page_end": 7, "text": "Total Liabilities | 14,518,107 | 14,643,916"}],
        "latency_ms": 1200,
    }
    data.update(changes)
    return data


@pytest.fixture
def page(monkeypatch):
    """Returns open(answer) -> the loaded page, with service.answer returning `answer`."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")
    monkeypatch.setattr(service, "startup", lambda: None)
    monkeypatch.setattr(service, "warm_up", lambda: None)
    monkeypatch.setattr(service, "seed_ids", lambda: ["d1"])
    monkeypatch.setattr(service, "list_documents",
                        lambda ids=None: [DOC] if ids is None or "d1" in ids else [])
    calls = []

    def open_page(answer=None):
        def fake_answer(question, doc_ids=None):
            calls.append((question, doc_ids))
            if isinstance(answer, Exception):
                raise answer
            return answer or result()
        monkeypatch.setattr(service, "answer", fake_answer)
        at = AppTest.from_file(SCRIPT, default_timeout=60).run()
        at.calls = calls
        return at

    return open_page


def ask(at, question="What were total liabilities?"):
    at.text_input[0].set_value(question)
    at.button[0].click().run()          # the form's "Ask" button
    return at


def all_markdown(at):
    return "\n".join(m.value for m in at.markdown)


def test_page_loads_with_the_document_and_three_tabs(page):
    at = page()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Ask", "How it works", "Evaluation"]
    assert at.sidebar.radio[0].options == ["Sample Audit Report"]


def test_answer_is_shown_with_its_verified_quote(page):
    at = ask(page())
    assert not at.exception
    assert at.calls == [("What were total liabilities?", ["d1"])]
    text = all_markdown(at)
    assert "Quote found in the document" in text
    assert "page 7" in text
    assert "14,518,107" in text


def test_dollar_amounts_are_not_turned_into_maths(page):
    # two "$" on one line would otherwise be rendered as a formula
    text = all_markdown(ask(page()))
    assert r"\$14,518,107 against \$14,643,916" in text


def test_declined_answer_is_shown_as_not_found(page):
    declined = result(answer="The excerpts do not state the audit fees.", abstained=True, claims=[])
    at = ask(page(declined))
    assert any("Not found in the document" in w.value for w in at.warning)


def test_unverified_quote_raises_a_caution(page):
    claim = dict(result()["claims"][0], verified=False)
    at = ask(page(result(claims=[claim], unverified_claims=1)))
    assert any("could not be found" in e.value for e in at.error)
    assert "Quote NOT found in the document" in all_markdown(at)


def test_busy_service_gives_a_friendly_message(page):
    at = ask(page(service.Busy("many people are asking right now; please try again in a minute")))
    assert not at.exception
    assert any("try again in a minute" in e.value for e in at.error)


def test_questions_per_visit_are_limited(page):
    at = page()
    at.session_state["asked"] = 25
    ask(at)
    assert at.calls == []                # the service was never called
    assert any("questions per visit" in e.value for e in at.error)
