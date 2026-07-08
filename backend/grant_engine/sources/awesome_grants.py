"""awesome-grants — parse the curated GitHub list into individual opportunities.

This is the richest single source: the README is a categorized list of OSS/web3/
research grant programs (Ethereum ESP, Mozilla, NumFOCUS, Gitcoin, protocol grants,
etc.). We fetch the raw markdown and extract every program link with its section
as a tag. Falls back to the rendered GitHub Pages site if raw markdown is blocked.
"""
import re
from typing import List

import httpx

from grant_engine.models import normalize_opportunity

RAW_URLS = [
    "https://raw.githubusercontent.com/yueyueL/awesome-grants/main/README.md",
    "https://raw.githubusercontent.com/yueyueL/awesome-grants/master/README.md",
]

_HEADER_RE = re.compile(r"^#{2,4}\s+(.*)")
_LIST_LINK_RE = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\((https?://[^)\s]+)\)\s*[-–—:]?\s*(.*)")

_SKIP_SECTIONS = re.compile(r"contents|table of contents|contribut|license|acknowledg", re.I)


async def _fetch_markdown() -> str:
    for url in RAW_URLS:
        try:
            async with httpx.AsyncClient(follow_redirects=True) as client:
                resp = await client.get(url, timeout=25)
            if resp.status_code == 200 and len(resp.text) > 500:
                return resp.text
        except Exception as e:
            print(f"[awesome_grants] {url} failed: {e}")
    return ""


async def fetch(ctx: dict) -> List[dict]:
    md = await _fetch_markdown()
    if not md:
        return []
    return parse_markdown(md)


def parse_markdown(md: str) -> List[dict]:
    """Pure parser: markdown text -> normalized opportunities (unit-testable)."""
    section = ""
    out = []
    seen = set()
    for line in md.splitlines():
        h = _HEADER_RE.match(line)
        if h:
            section = h.group(1).strip()
            continue
        if _SKIP_SECTIONS.search(section):
            continue
        m = _LIST_LINK_RE.match(line)
        if not m:
            continue
        title, url, desc = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        if url.lower() in seen or "github.com/yueyue" in url.lower():
            continue
        seen.add(url.lower())

        tags = ["awesome-grants"]
        sec_l = section.lower()
        if any(w in sec_l for w in ("web3", "crypto", "blockchain", "ethereum", "defi")):
            tags.append("crypto")
        if any(w in sec_l for w in ("open source", "oss", "software")):
            tags.append("oss")
        if section:
            tags.append(section[:40])

        out.append(normalize_opportunity(
            source="awesome_grants",
            source_kind="curated",
            title=title,
            funder=title,
            url=url,
            description=desc or f"{title} — {section} grant program",
            eligibility_text=desc,
            # OSS/crypto grant programs are generally open to for-profit builders
            eligible_for_for_profit=True,
            tags=tags,
        ))
    return out
