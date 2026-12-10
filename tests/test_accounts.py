import pytest
from fastapi import HTTPException

from app import accounts, config, store


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "max-ai-test.sqlite3"))
    monkeypatch.setattr(config, "AUTH_SECRET", "test-secret-that-is-long-enough-for-hmac-256")
    monkeypatch.setattr(config, "AUTH_TOKEN_TTL_SECONDS", 3600)
    store.init_db()


def test_register_and_login_round_trip():
    created = accounts.register("Test@Example.com", "correct-horse-battery")
    assert created["user"]["email"] == "test@example.com"
    identity = accounts.verify_token(created["access_token"])
    assert identity["id"] == created["user"]["id"]

    logged_in = accounts.login("test@example.com", "correct-horse-battery")
    assert accounts.verify_token(logged_in["access_token"])["email"] == "test@example.com"


def test_duplicate_email_is_rejected():
    accounts.register("same@example.com", "correct-horse-battery")
    with pytest.raises(HTTPException) as error:
        accounts.register("SAME@example.com", "another-correct-password")
    assert error.value.status_code == 409


def test_tampered_session_is_rejected():
    token = accounts.register("test@example.com", "correct-horse-battery")["access_token"]
    with pytest.raises(HTTPException) as error:
        accounts.verify_token(token + "x")
    assert error.value.status_code == 401


def test_login_attempts_are_limited():
    accounts.register("test@example.com", "correct-horse-battery")
    for _ in range(10):
        with pytest.raises(HTTPException) as error:
            accounts.login("test@example.com", "wrong-password")
        assert error.value.status_code == 401
    with pytest.raises(HTTPException) as error:
        accounts.login("test@example.com", "wrong-password")
    assert error.value.status_code == 429
