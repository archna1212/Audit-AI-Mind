import pytest
from fastapi.testclient import TestClient

import app.api  # noqa: F401  imported now, so its load_dotenv() reads .env before the fixture clears it
from app import auth

USERS = "asha:pass-one,ravi:pass:with:colons"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Every test starts from 'no login settings', whatever is in the owner's .env."""
    monkeypatch.delenv("APP_OPEN", raising=False)
    monkeypatch.delenv("APP_USERS", raising=False)


def test_users_are_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("APP_USERS", USERS)
    assert auth.load_users() == {"asha": "pass-one", "ravi": "pass:with:colons"}


def test_right_and_wrong_passwords(monkeypatch):
    monkeypatch.setenv("APP_USERS", USERS)
    assert auth.check_password("asha", "pass-one")
    assert not auth.check_password("asha", "pass-two")
    assert not auth.check_password("nobody", "pass-one")
    assert not auth.check_password("", "")


def test_missing_users_fails_closed(monkeypatch):
    monkeypatch.delenv("APP_USERS", raising=False)
    with pytest.raises(RuntimeError):
        auth.load_users()
    assert not auth.check_password("asha", "pass-one")


# --- the API's back door is locked too ------------------------------------------

def client(monkeypatch):
    monkeypatch.setenv("APP_USERS", USERS)
    from app.api import app
    return TestClient(app)          # not used as a context manager: no index is loaded


def test_query_without_login_is_refused(monkeypatch):
    r = client(monkeypatch).post("/query", json={"question": "total liabilities?"})
    assert r.status_code == 401


def test_query_with_wrong_password_is_refused(monkeypatch):
    r = client(monkeypatch).post("/query", json={"question": "total liabilities?"},
                                 auth=("asha", "wrong"))
    assert r.status_code == 401


def test_document_list_needs_login(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/documents").status_code == 401
    assert c.get("/documents", auth=("asha", "pass-one")).status_code == 200


def test_health_stays_open(monkeypatch):
    assert client(monkeypatch).get("/health").status_code == 200


# --- open mode: no login, but only when chosen explicitly --------------------------

def test_open_mode_needs_no_users(monkeypatch):
    monkeypatch.setenv("APP_OPEN", "1")
    monkeypatch.delenv("APP_USERS", raising=False)
    assert auth.load_users() == {}                 # no error: open was chosen


def test_open_mode_lets_api_calls_through(monkeypatch):
    monkeypatch.setenv("APP_OPEN", "1")
    from app.api import app
    assert TestClient(app).get("/documents").status_code == 200
