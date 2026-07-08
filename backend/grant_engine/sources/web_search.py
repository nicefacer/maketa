"""
Open-web grant search — searches the whole internet, not just curated sources.

Runs the analyzed request's search queries through a self-hosted SearXNG (open
source, no key) or a keyless DuckDuckGo fallback, keeps results that look like
grant/funding programs, and returns them as opportunities. This is what lets a
free-text request like "grants for women entrepreneurs / motherless homes" find
matching programs anywhere on the web.
"""
import re
from typing import List
from urllib.parse import urlparse

from app.services.websearch import web_search as _web_search
from grant_engine.models import normalize_opportunity

GRANT_HINT = re.compile(
    r"grant|fund|fellowship|scholarship|award|apply|foundation|rfp|bounty|"
    r"accelerator|philanthrop|endowment|stipend|microgrant",
    re.I,
)
# Search-engine / aggregator domains we don't want to store as "the opportunity".
_SKIP = re.compile(r"(google|bing|duckduckgo|youtube|wikipedia|reddit|facebook|twitter|x\.com|pinterest)\.", re.I)


def _fallback_queries(ctx: dict) -> List[str]:
    q = ctx.get("query") or " ".join(ctx.get("focus_areas", []))
    q = q.strip() or "small business"
    return [f"grants for {q}", f"{q} grant apply", f"{q} foundation grant united states"]


async def fetch(ctx: dict) -> List[dict]:
    queries = ctx.get("search_queries") or _fallback_queries(ctx)
    seen, out = set(), []
    for q in queries[:8]:
        for r in await _web_search(q):
            url = (r.get("url") or "").strip()
            if not url or url.lower() in seen or _SKIP.search(urlparse(url).netloc or ""):
                continue
            blob = f"{r.get('title', '')} {r.get('snippet', '')}"
            if not GRANT_HINT.search(blob):
                continue
            seen.add(url.lower())
            out.append(normalize_opportunity(
                source="web_search",
                source_kind="web",
                title=r.get("title") or url,
                url=url,
                description=r.get("snippet", ""),
                eligibility_text=r.get("snippet", ""),
                eligible_for_for_profit=None,   # unknown -> human/LLM decides
                tags=["web-search"],
            ))
            if len(out) >= 40:
                return out
    return out
