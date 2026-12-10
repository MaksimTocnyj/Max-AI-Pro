"""Safe SearXNG search and public-page reader for Max AI.

Fetched pages are untrusted reference material. URLs are validated before every
request/redirect; private, loopback, link-local and reserved destinations are blocked.
"""
import asyncio
import ipaddress
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse, urljoin

import httpx
from . import config

MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_PAGE_CHARS = 16000
MAX_REDIRECTS = 3


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "title":
            self.in_title = True
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header", "form"}:
            self.skip += 1
        elif tag in {"p", "div", "br", "li", "h1", "h2", "h3", "article", "section"} and not self.skip:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header", "form"} and self.skip:
            self.skip -= 1
        elif tag in {"p", "div", "li", "article", "section"} and not self.skip:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_title:
            value = " ".join(data.split())
            if value:
                self.title_parts.append(value)
        if not self.skip:
            value = " ".join(data.split())
            if value:
                self.parts.append(value)

    @property
    def title(self):
        return " ".join(self.title_parts).strip()[:300]


async def _public_url(url: str, allow_configured_search_host: bool = False) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only HTTP(S) pages are allowed")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in URLs are not allowed")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith((".localhost", ".local")):
        raise ValueError("Local and metadata hosts are blocked")
    trusted_internal = False
    if allow_configured_search_host and config.SEARXNG_URL:
        configured = urlparse(config.SEARXNG_URL)
        trusted_internal = (host == (configured.hostname or "").rstrip(".").lower()
                            and parsed.scheme == "http" and not parsed.username and not parsed.password)
    try:
        ip = ipaddress.ip_address(host)
        addresses = [ip]
    except ValueError:
        loop = asyncio.get_running_loop()
        records = await loop.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80),
                                         type=socket.SOCK_STREAM)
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
        response = await client.get(base + "/search",
                                    params={"q": query, "format": "json", "language": "all"})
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
    current = await _public_url(url)
    headers = {"User-Agent": "MaxAI/1.0 (+public web research)"}
    response_url = current
    content_type = ""
    raw = ""
    async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=8),
                                 follow_redirects=False, headers=headers) as client:
        for hop in range(MAX_REDIRECTS + 1):
            async with client.stream("GET", current) as response:
                if response.is_redirect:
                    if hop == MAX_REDIRECTS:
                        return {"url": current, "error": "Too many redirects"}
                    target = urljoin(current, response.headers.get("location", ""))
                    current = await _public_url(target)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                if "text/html" not in content_type and "text/plain" not in content_type:
                    return {"url": str(response.url), "error": "Only HTML and plain-text pages are supported"}
                chunks = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_PAGE_BYTES:
                        return {"url": str(response.url), "error": "Page exceeds the 2 MB text extraction limit"}
                    chunks.append(chunk)
                response_url = str(response.url)
                encoding = response.encoding or "utf-8"
                raw = b"".join(chunks).decode(encoding, errors="replace")
                break
    if "text/plain" in content_type:
        title = response_url[:300]
        text = raw
    else:
        parser = _TextExtractor()
        parser.feed(raw)
        title = parser.title or response_url[:300]
        text = "\n".join(parser.parts)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return {"url": response_url, "title": title, "content": text[:MAX_PAGE_CHARS],
            "truncated": len(text) > MAX_PAGE_CHARS, "content_type": content_type}


async def research_web(query: str, limit: int = 6, pages: int = 2):
    """Search, open a small set of top public sources, and return source-linked extracts."""
    found = await search_web(query, limit)
    if found.get("error"):
        return found
    selected = (found.get("results") or [])[:max(1, min(int(pages), 3))]
    semaphore = asyncio.Semaphore(2)

    async def read_source(item):
        async with semaphore:
            try:
                page = await open_web_page(item["url"])
                if page.get("error"):
                    return {"title": item["title"], "url": item["url"], "error": page["error"]}
                return {"title": page.get("title") or item["title"], "url": page["url"],
                        "published": item.get("published"), "search_snippet": item.get("snippet", ""),
                        "content": (page.get("content") or "")[:5000],
                        "truncated": page.get("truncated", False)}
            except Exception as exc:
                return {"title": item.get("title", "Source"), "url": item.get("url", ""),
                        "error": str(exc)[:240]}

    pages_data = await asyncio.gather(*(read_source(item) for item in selected))
    return {"query": found["query"], "search_results": found.get("results", []),
            "sources_opened": len([p for p in pages_data if p.get("content")]),
            "sources": pages_data}
