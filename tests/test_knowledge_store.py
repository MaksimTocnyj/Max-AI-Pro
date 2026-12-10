from app import config, store


def test_knowledge_document_deduplicates_by_hash(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "knowledge.sqlite3"))
    store.init_db()

    first = store.add_knowledge_document("Python", "Python is a programming language.", "https://python.org", content_hash="sha256-example")
    second = store.add_knowledge_document("Duplicate", "Python is a programming language.", "https://python.org", content_hash="sha256-example")

    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert first["id"] == second["id"]


def test_knowledge_search_returns_indexed_text(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "knowledge.sqlite3"))
    store.init_db()
    store.add_knowledge_document("Python guide", "Python supports asynchronous programming with async and await.")

    results = store.search_knowledge("asynchronous programming")
    assert results
    assert "asynchronous programming" in results[0]["chunk_text"]
