"""Grants.gov search2 — keyless federal grant search."""
from typing import List

import httpx

from grant_engine.models import normalize_opportunity

SEARCH_URL = "https://api.grants.gov/v1/api/search2"

# Grants.gov applicantType codes that a for-profit can apply under.
FOR_PROFIT_CODES = {"23", "25", "99"}  # small biz, other for-profit, unrestricted


async def fetch(ctx: dict) -> List[dict]:
    keyword = (ctx.get("query") or " ".join(ctx.get("focus_areas", [])))[:200] or "small business"
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                SEARCH_URL,
                json={"keyword": keyword, "oppStatuses": "posted|forecasted", "rows": 50},
                timeout=30,
            )
        resp.raise_for_status()
        hits = resp.json().get("data", {}).get("oppHits", [])
    except Exception as e:
        print(f"[grants_gov] failed: {e}")
        return []

    out = []
    for h in hits:
        codes = set(h.get("applicantTypes", []) or [])
        eligible = bool(codes & FOR_PROFIT_CODES) if codes else None
        out.append(normalize_opportunity(
            source="grants_gov",
            source_kind="api",
            title=h.get("title", ""),
            funder=h.get("agencyName") or h.get("agencyCode", ""),
            url=f"https://www.grants.gov/search-results-detail/{h.get('id')}" if h.get("id") else "",
            description=h.get("title", ""),
            posted_date=h.get("openDate"),
            close_date=h.get("closeDate"),
            eligible_for_for_profit=eligible,
            tags=["federal"],
        ))
    return out
