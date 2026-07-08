"""SBIR.gov solicitations — keyless, for-profit-only R&D funding."""
from typing import List

import httpx

from grant_engine.models import normalize_opportunity

URL = "https://api.www.sbir.gov/public/api/solicitations"


async def fetch(ctx: dict) -> List[dict]:
    keyword = (ctx.get("query") or " ".join(ctx.get("focus_areas", [])))[:200] or "software"
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(URL, params={"keyword": keyword, "open": "true"}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[sbir_gov] failed: {e}")
        return []

    if not isinstance(data, list):
        return []

    out = []
    for s in data[:50]:
        out.append(normalize_opportunity(
            source="sbir_gov",
            source_kind="api",
            title=s.get("solicitation_title", ""),
            funder=s.get("agency", ""),
            url=s.get("solicitation_agency_url") or s.get("sbir_solicitation_link", ""),
            description=s.get("solicitation_title", ""),
            close_date=s.get("close_date"),
            posted_date=s.get("open_date"),
            # SBIR is for-profit small business only, by definition
            eligible_for_for_profit=True,
            tags=["sbir", "r&d", "for-profit"],
        ))
    return out
