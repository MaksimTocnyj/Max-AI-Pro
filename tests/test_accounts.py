import pytest
from fastapi import HTTPException

from app import accounts, config, store


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "max-ai-test.sqlite3"))
    monkeypatch.setattr(config, "AUTH_SECRET", "test-secret-that-is-long-enough-for-hmac-256")
    monkeypatch.setattr(config, "AUTH_TOKEN_TTL_SECONDS", 3600)
    store.init_db()


def test_registration_allows_login_before_optional_email_verification():
    created = accounts.register("Test@Example.com", "correct-horse-battery")
    assert created["user"]["email"] == "test@example.com"
    logged_in_before_verification = accounts.login("test@example.com", "correct-horse-battery")
    assert accounts.verify_token(logged_in_before_verification["access_token"])["email_verified"] is False

    verified = accounts.verify_email(created["verification_token"])
    identity = accounts.verify_token(verified["access_token"])
    assert identity["id"] == created["user"]["id"]
    assert identity["email_verified"] is True

    logged_in = accounts.login("test@example.com", "correct-horse-battery")
    assert accounts.verify_token(logged_in["access_token"])["email"] == "test@example.com"


def test_duplicate_email_is_rejected():
    accounts.register("same@example.com", "correct-horse-battery")
    with pytest.raises(HTTPException) as error:
        accounts.register("SAME@example.com", "another-correct-password")
    assert error.value.status_code == 409


def test_tampered_session_is_rejected():
    created = accounts.register("test@example.com", "correct-horse-battery")
    verified = accounts.verify_email(created["verification_token"])
    with pytest.raises(HTTPException) as error:
        accounts.verify_token(verified["access_token"] + "x")
    assert error.value.status_code == 401


def test_verification_token_is_one_time_and_expires():
    created = accounts.register("test@example.com", "correct-horse-battery")
    accounts.verify_email(created["verification_token"])
    with pytest.raises(HTTPException) as error:
        accounts.verify_email(created["verification_token"])
    assert error.value.status_code == 400


def test_login_attempts_are_limited():
    created = accounts.register("test@example.com", "correct-horse-battery")
    accounts.verify_email(created["verification_token"])
    for _ in range(10):
        with pytest.raises(HTTPException) as error:
            accounts.login("test@example.com", "wrong-password")
        assert error.value.status_code == 401
    with pytest.raises(HTTPException) as error:
        accounts.login("test@example.com", "wrong-password")
    assert error.value.status_code == 429



def test_change_password_requires_current_password_and_updates_credentials():
    created = accounts.register("change@example.com", "old-correct-password")
    account_id = created["user"]["id"]
    with pytest.raises(HTTPException) as error:
        accounts.change_password(account_id, "wrong-password", "new-correct-password")
    assert error.value.status_code == 401

    accounts.change_password(account_id, "old-correct-password", "new-correct-password")
    with pytest.raises(HTTPException) as error:
        accounts.login("change@example.com", "old-correct-password")
    assert error.value.status_code == 401
    assert accounts.login("change@example.com", "new-correct-password")["access_token"]


def test_change_password_rejects_short_new_password():
    created = accounts.register("short@example.com", "old-correct-password")
    with pytest.raises(HTTPException) as error:
        accounts.change_password(created["user"]["id"], "old-correct-password", "short")
    assert error.value.status_code == 422



def test_password_change_invalidates_existing_sessions():
    created = accounts.register("sessions@example.com", "old-correct-password")
    session = accounts.issue_session(created["user"]["id"], created["user"]["email"])
    assert accounts.verify_token(session["access_token"])["email"] == "sessions@example.com"

    accounts.change_password(created["user"]["id"], "old-correct-password", "new-correct-password")
    with pytest.raises(HTTPException) as error:
        accounts.verify_token(session["access_token"])
    assert error.value.status_code == 401
    fresh = accounts.login("sessions@example.com", "new-correct-password")
    assert accounts.verify_token(fresh["access_token"])["email"] == "sessions@example.com"



def test_profile_update_normalizes_name_and_keeps_email():
    created = accounts.register("profile@example.com", "correct-horse-battery")
    user_id = created["user"]["id"]
    profile = accounts.update_profile(user_id, "  Max   User  ")
    assert profile["display_name"] == "Max User"
    assert profile["email"] == "profile@example.com"
    assert accounts.verify_token(accounts.login("profile@example.com", "correct-horse-battery")["access_token"])["display_name"] == "Max User"


def test_profile_name_length_is_bounded():
    created = accounts.register("longname@example.com", "correct-horse-battery")
    with pytest.raises(HTTPException) as error:
        accounts.update_profile(created["user"]["id"], "x" * 61)
    assert error.value.status_code == 422


def test_password_reset_is_single_use_and_revokes_sessions():
    created = accounts.register("reset@example.com", "old-correct-password")
    session = accounts.issue_session(created["user"]["id"], created["user"]["email"])
    reset_token = accounts.create_password_reset("reset@example.com")
    assert reset_token
    accounts.reset_password(reset_token, "new-correct-password")
    with pytest.raises(HTTPException) as error:
        accounts.verify_token(session["access_token"])
    assert error.value.status_code == 401
    assert accounts.login("reset@example.com", "new-correct-password")["access_token"]
    with pytest.raises(HTTPException) as error:
        accounts.reset_password(reset_token, "another-correct-password")
    assert error.value.status_code == 400


def test_password_reset_unknown_email_does_not_disclose_account():
    assert accounts.create_password_reset("missing@example.com") is None
