from app import config, store


def test_uploaded_file_list_and_delete_are_account_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "files.sqlite3"))
    store.init_db()
    store.save_app_file("file-a", "account-a", "notes.txt", "text/plain", "private text")
    assert store.list_app_files("account-a")[0]["filename"] == "notes.txt"
    assert store.list_app_files("account-b") == []
    assert store.delete_app_file("file-a", "account-b") is False
    assert store.get_app_files(["file-a"], "account-b") == []
    assert store.delete_app_file("file-a", "account-a") is True
    assert store.list_app_files("account-a") == []
