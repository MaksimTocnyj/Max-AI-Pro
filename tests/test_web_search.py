import asyncio

import pytest

from app import web_search
from app.web_search import _TextExtractor, _public_url


def test_html_extractor_keeps_title_and_visible_text():
    parser = _TextExtractor()
    parser.feed("<html><head><title>Research Page</title><script>secret()</script></head>"
                "<body><h1>Public facts</h1><p>Useful text</p><style>.x{}</style></body></html>")
    assert parser.title == "Research Page"
    extracted = "\n".join(parser.parts)
    assert "Public facts" in extracted
    assert "Useful text" in extracted
    assert "secret" not in extracted
    assert ".x" not in extracted


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/admin",
    "http://10.0.0.2/",
    "http://169.254.169.254/latest/meta-data/",
    "file:///etc/passwd",
    "https://user:pass@example.com/",
])
def test_private_and_non_http_destinations_are_rejected(url):
    with pytest.raises(ValueError):
        asyncio.run(_public_url(url))


def test_research_opens_only_requested_top_sources(monkeypatch):
    async def fake_search(query, limit):
        return {"query": query, "results": [
            {"title": "A", "url": "https://a.example", "snippet": "first"},
            {"title": "B", "url": "https://b.example", "snippet": "second"},
            {"title": "C", "url": "https://c.example", "snippet": "third"},
        ][:limit]}

    async def fake_open(url):
        return {"url": url, "title": url, "content": "Readable source text", "truncated": False}

    monkeypatch.setattr(web_search, "search_web", fake_search)
    monkeypatch.setattr(web_search, "open_web_page", fake_open)
    result = asyncio.run(web_search.research_web("topic", limit=3, pages=2))
    assert result["sources_opened"] == 2
    assert [item["url"] for item in result["sources"]] == ["https://a.example", "https://b.example"]
