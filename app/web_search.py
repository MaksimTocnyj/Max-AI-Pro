"""Safe SearXNG search and public-page reader for Max AI."""
import asyncio
import ipaddress
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse, urljoin

import httpx
from . import config


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style", "noscript", "svg", "nav", "footer", "header"}:
            self.skip += 1
    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style", "noscript", "svg", "nav", "footer", "header"} and self.skip:
            self.skip -= 1
    def handle_data(self, data):
        if not self.skip:
            text = " ".join(data.split())
            if text:
                self.parts.append(text)


async def _public_url(url: str, allow_configured_search_host: bool = False) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only HTTP(S) pages are allowed")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URLs are not allowed")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError("Local and metadata hosts are blocked")
    trusted_internal = False
    if allow_configured_search_host and config.SEARXNG_URL:
        configured = urlparse(config.SEARXNG_URL)
        trusted_internal = (
            host == (configured.hostname or "").rstrip(".").lower()
            and parsed.scheme == "http"
            and not parsed.username and not parsed.password
        )
    try:
        ip = ipaddress.ip_address(host)
        addresses = [ip]
    except ValueError:
        loop = asyncio.get_running_loop()
        records = await loop.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(row[4][0].split("%")[0]) for row in records]
    if not addresses or (not trusted_internal and any(not ip.is_global for ip in addresses)):
        raise ValueError("Private, reserved, and non-public IP addresses are blocked")
    return url


async def search_web(query: str, limit: int = 5):
    if not config.SEARXNG_URL:
        return {"error": "Web search is not configured. Set SEARXNG_URL to a trusted SearXNG instance."}
    query = " ".join(str(query).split())[:500]
    if not query:
        return {"error": "Search query is empty"}
    base = config.SEARXNG_URL
    await _public_url(base, allow_configured_search_host=True)
    async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
        response = await client.get(base + "/search", params={"q": query, "format": "json", "language": "all"})
        response.raise_for_status()
        data = response.json()
    results = []
    for item in data.get("results", [])[:max(1, min(int(limit), 8))]:
        url = item.get("url", "")
        try:
            await _public_url(url)
        except Exception:
            continue
        results.append({
            "title": str(item.get("title") or "Без названия")[:300],
            "url": url,
            "snippet": str(item.get("content") or "")[:1000],
            "published": item.get("publishedDate"),
            "engine": item.get("engine"),
        })
    return {"query": query, "results": results}


async def open_web_page(url: str):
    await _public_url(url)
    headers = {"User-Agent": "MaxAI/1.0 (+public web research; contact: operator)"}
    async with httpx.AsyncClient(timeout=20, follow_redirects=False, headers=headers) as client:
        response = await client.get(url)
        if response.is_redirect:
            target = urljoin(url, response.headers.get("location", ""))
            await _public_url(target)
            response = await client.get(target)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        if "text/html" not in content_type and "text/plain" not in content_type:
            return {"url": url, "error": "Only HTML and plain-text pages are supported"}
        raw = response.text[:2_000_000]
    if "text/plain" in content_type:
        text = raw
    else:
        parser = _TextExtractor()
        parser.feed(raw)
        text = "\n".join(parser.parts)
    return {"url": str(response.url), "title": response.headers.get("title", ""), "content": text[:16000]}
