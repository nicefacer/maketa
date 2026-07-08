"""Shared helpers for HTML-scraping sources."""
import re
from typing import List, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (compatible; GrantDiscoveryBot/1.0)"

# Anchor text that signals a real funding program (vs nav/footer noise).
_PROGRAM_HINTS = re.compile(
    r"grant|fund|fellowship|award|program|apply|rfp|call for|bounty|"
    r"scholarship|prize|accelerator|residency|sponsor",
    re.I,
)
_NOISE = re.compile(
    r"^(home|about|contact|login|sign in|privacy|terms|blog|careers|team|"
    r"twitter|github|linkedin|discord|menu|back|next|read more)$",
    re.I,
)


async def fetch_html(url: str, timeout: float = 20.0) -> Optional[str]:
    try:
        async with httpx.AsyncClient(headers={"User-Agent": UA}, follow_redirects=True) as client:
            resp = await client.get(url, timeout=timeout)
        if resp.status_code >= 400:
            print(f"[grant source] {url} -> HTTP {resp.status_code}")
            return None
        return resp.text
    except Exception as e:
        print(f"[grant source] fetch failed {url}: {e}")
        return None


def extract_program_links(html: str, base_url: str, limit: int = 60) -> List[dict]:
    """Generic: pull anchors that look like funding programs from a listing page.

    Returns list of {title, url, context}. Deterministic and resilient — used as
    the default parser for curated pages that don't need a bespoke one.
    """
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    seen = set()
    out = []
    for a in soup.find_all("a", href=True):
        text = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if not text or len(text) < 4 or len(text) > 160:
            continue
        if _NOISE.match(text):
            continue
        href = a["href"].strip()
        if href.startswith(("#", "mailto:", "javascript:")):
            continue
        full = urljoin(base_url, href)
        if urlparse(full).scheme not in ("http", "https"):
            continue

        # Keep links whose text OR nearby context looks like a program
        context = ""
        parent = a.find_parent(["li", "p", "td", "div"])
        if parent:
            context = re.sub(r"\s+", " ", parent.get_text(" ", strip=True))[:400]
        if not (_PROGRAM_HINTS.search(text) or _PROGRAM_HINTS.search(context)):
            continue

        key = full.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": text, "url": full, "context": context})
        if len(out) >= limit:
            break
    return out
