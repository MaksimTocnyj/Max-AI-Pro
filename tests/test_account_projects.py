import pytest
from fastapi import HTTPException

from app import accounts, config, store


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "projects.sqlite3"))
    monkeypatch.setattr(config, "AUTH_SECRET", "test-secret-that-is-long-enough-for-hmac-256")
    store.init_db()


def test_account_projects_crud_and_isolation():
    first = accounts.register("first-project@example.com", "correct-horse-battery")
    second = accounts.register("second-project@example.com", "correct-horse-battery")
    a = first["user"]["id"]
    b = second["user"]["id"]

    project = store.create_account_project(a, "Research", "Private notes")
    assert project["name"] == "Research"
    assert [p["id"] for p in store.list_account_projects(a)] == [project["id"]]
    assert store.list_account_projects(b) == []

    updated = store.update_account_project(a, project["id"], "Research v2", "Updated")
    assert updated["name"] == "Research v2"
    assert updated["description"] == "Updated"
    assert store.update_account_project(b, project["id"], "Hijack", "") is None
    assert not store.delete_account_project(b, project["id"])
    assert store.delete_account_project(a, project["id"])
    assert store.list_account_projects(a) == []
