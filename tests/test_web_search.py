import asyncio

import pytest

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
