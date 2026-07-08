"""
Shared open-web search — one correct implementation used by BOTH the outreach
lead-discovery and the grant discovery engine.

Order of preference:
  1. Self-hosted SearXNG (open source, NO rate limits) when SEARXNG_URL is set.
  2. DuckDuckGo 'lite' endpoint (GET, scraper-friendly, keyless).
  3. DuckDuckGo 'html' endpoint (POST — GET is blocked/returns empty).

Returns [{"url", "title", "snippet"}]. Keyless DuckDuckGo rate-limits under load;
for reliable, high-volume search configure SEARXNG_URL.
"""
from typing import List
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings

UA = "Mozilla/5.0 (compatible; DiscoveryBot/1.0)"


async def web_search(query: str, region: str = "us-en") -> List[dict]:
    if settings.SEARXNG_URL:
        try:
            r = await _searxng(query)
            if r:
                return r
        except Exception as e:
            print(f"[websearch] SearXNG failed ({e}); DDG fallback")
    for fn in (_ddg_lite, _ddg_html):
        try:
            r = await fn(query, region)
            if r:
                return r
        except Exception as e:
            print(f"[websearch] {fn.__name__} failed: {e}")
    return []


async def web_search_urls(query: str, region: str = "us-en") -> List[str]:
    return [r["url"] for r in await web_search(query, region) if r.get("url")]


async def _searxng(query: str) -> List[dict]:
    base = settings.SEARXNG_URL.rstrip("/")
    async with httpx.AsyncClient() as c:
        resp = await c.get(f"{base}/search",
                           params={"q": query, "format": "json", "language": "en-US"}, timeout=20)
        data = resp.json()
    return [{"url": r.get("url"), "title": r.get("title", ""), "snippet": r.get("content", "")}
            for r in data.get("results", []) if r.get("url")]


def _decode_ddg_href(href: str) -> str:
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    if "uddg=" in href:
        qs = parse_qs(urlparse(href).query)
        return unquote(qs["uddg"][0]) if qs.get("uddg") else ""
    return href


async def _ddg_lite(query: str, region: str) -> List[dict]:
    async with httpx.AsyncClient(headers={"User-Agent": UA}) as c:
        r = await c.get("https://lite.duckduckgo.com/lite/", params={"q": query, "kl": region},
                        timeout=20, follow_redirects=True)
    soup = BeautifulSoup(r.text, "html.parser")
    links = soup.select("a.result-link")
    snippets = soup.select(".result-snippet")
    out = []
    for i, a in enumerate(links):
        url = _decode_ddg_href(a.get("href", ""))
        if url:
            out.append({"url": url, "title": a.get_text(" ", strip=True),
                        "snippet": snippets[i].get_text(" ", strip=True) if i < len(snippets) else ""})
    return out


async def _ddg_html(query: str, region: str) -> List[dict]:
    # NOTE: this endpoint requires POST — a GET returns an empty page.
    async with httpx.AsyncClient(headers={"User-Agent": UA}) as c:
        r = await c.post("https://html.duckduckgo.com/html/", data={"q": query, "kl": region},
                         timeout=20, follow_redirects=True)
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for res in soup.select(".result"):
        a = res.select_one("a.result__a")
        if not a:
            continue
        url = _decode_ddg_href(a.get("href", ""))
        snip = res.select_one(".result__snippet")
        if url:
            out.append({"url": url, "title": a.get_text(" ", strip=True),
                        "snippet": snip.get_text(" ", strip=True) if snip else ""})
    return out
