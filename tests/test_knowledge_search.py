import hashlib

from app import config, store


def test_knowledge_index_search_stats_and_delete(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "knowledge.sqlite3"))
    store.init_db()
    content = "Max AI uses a local SQLite FTS5 knowledge index for searchable reference documents."
    digest = hashlib.sha256(content.encode()).hexdigest()
    added = store.add_knowledge_document("Architecture", content, "https://example.org/docs", content_hash=digest)
    assert added["duplicate"] is False
    duplicate = store.add_knowledge_document("Architecture", content, "https://example.org/docs", content_hash=digest)
    assert duplicate["duplicate"] is True
    results = store.search_knowledge("SQLite knowledge index", limit=5)
    assert results
    assert results[0]["title"] == "Architecture"
    assert results[0]["source"] == "https://example.org/docs"
    assert results[0]["excerpt"]
    assert store.knowledge_stats() == {"documents": 1, "chunks": 1, "indexed_chunks": 1}
    assert store.delete_knowledge_document(added["id"]) is True
    assert store.knowledge_stats()["indexed_chunks"] == 0

def test_account_knowledge_is_private_and_searchable(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "private.sqlite3"))
    store.init_db()
    store.add_account_knowledge_document("account-a", "Private notes",
        "Project Aurora uses a secure private retrieval index.", "owner notes")
    assert store.search_account_knowledge("account-a", "Aurora retrieval")
    assert store.search_account_knowledge("account-b", "Aurora retrieval") == []
    assert store.account_knowledge_stats("account-a") == {"documents": 1, "chunks": 1}
    doc_id = store.list_account_knowledge_documents("account-a")[0]["id"]
    assert store.delete_account_knowledge_document("account-b", doc_id) is False
    assert store.delete_account_knowledge_document("account-a", doc_id) is True
