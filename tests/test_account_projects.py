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


def test_project_links_for_chats_and_files_are_account_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "project-links.sqlite3"))
    store.init_db()
    first = accounts.register("links-a@example.com", "correct-horse-battery")
    second = accounts.register("links-b@example.com", "correct-horse-battery")
    a, b = first["user"]["id"], second["user"]["id"]
    project = store.create_account_project(a, "Alpha", "")
    foreign_project = store.create_account_project(b, "Beta", "")

    store.save("max-app-chat-a", a, "user", "hello")
    assert store.set_app_chat_project(a, "chat-a", project["id"]) == project["id"]
    assert store.set_app_chat_project(a, "chat-a", foreign_project["id"]) is None
    assert store.set_app_chat_project(b, "chat-a", project["id"]) is None
    assert store.list_app_chats(a)[0]["project_id"] == project["id"]

    store.save_app_file("file-a", a, "notes.txt", "text/plain", "private")
    assert store.set_app_file_project(a, "file-a", project["id"]) == project["id"]
    assert store.set_app_file_project(a, "file-a", foreign_project["id"]) is None
    assert store.set_app_file_project(b, "file-a", project["id"]) is None
    assert store.list_app_files(a)[0]["project_id"] == project["id"]

    assert store.delete_account_project(a, project["id"]) is True
    assert store.list_app_chats(a)[0]["project_id"] is None
    assert store.list_app_files(a)[0]["project_id"] is None
