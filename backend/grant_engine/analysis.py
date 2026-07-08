"""
Per-opportunity deep analysis: fetch the opportunity page and produce a structured
breakdown — about, requirements, eligibility, what the grantor wants, how WE qualify,
deadline, award — plus the fetched page text ("full page"). Uses an LLM when a key
is configured, otherwise a deterministic heuristic. Results are cached on the row.
"""
import json
import re
from typing import Dict, List, Optional

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.services import llm

UA = "Mozilla/5.0 (compatible; GrantDiscoveryBot/1.0)"
_DEADLINE_RE = re.compile(
    r"(deadline|due date|closes?|apply by|submission[s]? due|close date)[^.\n]{0,80}",
    re.I,
)
_AWARD_RE = re.compile(r"(\$[\d,]+(?:\.\d+)?\s*(?:k|m|million|thousand)?)", re.I)


async def fetch_page_text(url: str) -> str:
    if not url:
        return ""
    try:
        async with httpx.AsyncClient(headers={"User-Agent": UA}, follow_redirects=True) as c:
            resp = await c.get(url, timeout=20)
        if resp.status_code >= 400:
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")
        for t in soup(["script", "style", "nav", "footer", "header", "form", "svg"]):
            t.decompose()
        text = soup.get_text(" ", strip=True)
        return re.sub(r"\s+", " ", text)
    except Exception as e:
        print(f"[grant analysis] fetch failed {url}: {e}")
        return ""


async def analyze_opportunity(opp: dict) -> dict:
    page = await fetch_page_text(opp.get("url") or "")
    excerpt = page[:6000]

    if llm.is_configured():
        try:
            detail = await _analyze_via_llm(opp, page)
            detail["analyzed_with"] = f"llm ({llm.active_model()})"
        except Exception as e:
            print(f"[grant analysis] LLM failed, heuristic: {e}")
            detail = _analyze_heuristic(opp, page)
    else:
        detail = _analyze_heuristic(opp, page)

    detail["page_excerpt"] = excerpt
    detail["source_url"] = opp.get("url")
    detail["page_fetched"] = bool(page)
    return detail


async def _analyze_via_llm(opp: dict, page: str) -> dict:
    prompt = f"""You are a grants analyst helping a company decide whether to apply.

OUR COMPANY:
{settings.GRANT_COMPANY_PROFILE}

OPPORTUNITY:
Title: {opp.get('title')}
Funder: {opp.get('funder')}
Source: {opp.get('source')}
URL: {opp.get('url')}
Known description: {opp.get('description_raw') or ''}

PAGE CONTENT (may be partial):
{page[:9000]}

Analyze and return ONLY JSON with these string/array fields:
{{
  "about": "2-3 sentences: what this funding opportunity is",
  "requirements": ["concrete things an applicant must do/submit"],
  "eligibility": "who is eligible (and whether a for-profit company qualifies)",
  "grantor_wants": "what the funder is really looking for / their priorities",
  "how_we_qualify": "honest assessment of how WELL our company fits, referencing our profile; say plainly if it's a weak fit",
  "win_strategy": "what we should emphasize to win this",
  "deadline": "application deadline if stated, else 'not stated'",
  "award_amount": "funding amount/range if stated, else 'not stated'",
  "application_process": "how to apply, in brief"
}}
Do not invent facts not supported by the page or description. If unknown, say 'not stated'."""

    raw = await llm.complete_json(prompt, max_tokens=1200)
    data = json.loads(raw)
    if isinstance(data.get("requirements"), str):
        data["requirements"] = [data["requirements"]]
    return data


def _analyze_heuristic(opp: dict, page: str) -> dict:
    """No-LLM fallback: pull what we can from the page + known metadata."""
    text = " ".join([opp.get("description_raw") or "", page])
    deadline = "not stated"
    if opp.get("close_date"):
        deadline = str(opp["close_date"])
    else:
        m = _DEADLINE_RE.search(text)
        if m:
            deadline = m.group(0).strip()[:120]

    awards = _AWARD_RE.findall(page)
    award = awards[0] if awards else "not stated"

    elig = "For-profit eligible" if opp.get("eligible_for_for_profit") else \
           ("Nonprofit only" if opp.get("eligible_for_for_profit") is False else "Check the page — eligibility unclear")

    return {
        "about": opp.get("description_raw") or opp.get("title"),
        "requirements": ["See the opportunity page for full requirements."],
        "eligibility": elig,
        "grantor_wants": f"{opp.get('funder') or 'The funder'} — review the page for stated priorities. "
                         "(Add an ANTHROPIC_API_KEY or OPENAI_API_KEY to enable AI fit analysis.)",
        "how_we_qualify": "AI fit analysis is unavailable without an LLM key. "
                          "Based on tags, this looks like a "
                          f"{', '.join(opp.get('tags', []) or ['general'])} program.",
        "win_strategy": "not stated",
        "deadline": deadline,
        "award_amount": award,
        "application_process": "See the opportunity page.",
        "analyzed_with": "heuristic",
    }
