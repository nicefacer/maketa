"""
Analyze a plain-language funding request into structured search intent.

e.g. "private grants for women entrepreneurs and motherless homes" ->
  focus_areas, keywords, eligibility_signals (women-owned, single-parent, ...),
  and 6-8 open-web search queries to actually find matching grant programs.

Uses the provider-agnostic LLM when configured; deterministic heuristic otherwise.
"""
import json
import re
from typing import Dict, List

from app.services import llm

_SIGNAL_HINTS = {
    "women-owned": r"\bwomen?\b|\bfemale\b",
    "minority-owned": r"\bminorit|\bblack\b|\bhispanic|\blatin|\bindigenous|\bnative\b",
    "single-parent": r"\bsingle (parent|mother|father)|\bmotherless|\borphan",
    "veteran-owned": r"\bveteran|\bmilitary\b",
    "rural": r"\brural\b|\bfarm",
    "nonprofit": r"\bnonprofit|\bnon-profit|\b501",
    "youth": r"\byouth\b|\bchildren\b|\bkids\b",
    "small-business": r"\bsmall business|\bstartup|\bentrepreneur",
}


def _detect_signals(text: str) -> List[str]:
    low = text.lower()
    return [sig for sig, pat in _SIGNAL_HINTS.items() if re.search(pat, low)]


async def analyze_request(request_text: str) -> Dict:
    request_text = (request_text or "").strip()
    if not request_text:
        return {"focus_areas": [], "keywords": [], "eligibility_signals": [],
                "entity_type": "unknown", "search_queries": [], "analyzed_with": "none"}

    if llm.is_configured():
        try:
            data = await _via_llm(request_text)
            data["analyzed_with"] = f"llm ({llm.active_model()})"
            return data
        except Exception as e:
            print(f"[request_analyzer] LLM failed, heuristic: {e}")

    return _heuristic(request_text)


async def _via_llm(request_text: str) -> Dict:
    prompt = f"""You help a US organization find matching grant/funding programs.

Funding request (plain language): "{request_text}"

Return ONLY JSON:
{{
  "focus_areas": ["short topical areas, e.g. 'women entrepreneurship', 'housing for orphans'"],
  "keywords": ["key terms to match against opportunity text"],
  "eligibility_signals": ["applicable applicant traits: women-owned, minority-owned, single-parent, veteran-owned, rural, nonprofit, small-business, youth"],
  "entity_type": "for_profit | nonprofit | individual | unknown",
  "search_queries": ["6-8 web search queries that would surface REAL grant PROGRAM pages for this request; US-focused; vary phrasing, include things like 'grants for X', 'X foundation grant apply', 'private grant X United States'"]
}}
Only include eligibility_signals actually implied by the request."""
    raw = await llm.complete_json(prompt, max_tokens=700)
    data = json.loads(raw)
    for k in ("focus_areas", "keywords", "eligibility_signals", "search_queries"):
        v = data.get(k)
        data[k] = v if isinstance(v, list) else ([v] if v else [])
    data.setdefault("entity_type", "unknown")
    if not data["search_queries"]:
        data["search_queries"] = _heuristic(request_text)["search_queries"]
    return data


def _heuristic(request_text: str) -> Dict:
    base = re.sub(r"\b(find|search|for|a|an|the|private|grant|grants|funding|please|me|us|i|am|looking|to)\b",
                  " ", request_text, flags=re.I)
    base = re.sub(r"\s+", " ", base).strip() or request_text
    signals = _detect_signals(request_text)
    queries = [
        f"grants for {base}",
        f"{base} grant apply",
        f"{base} foundation grant united states",
        f"private grant {base}",
        f"{base} grant program 2026",
        f"nonprofit grant {base}",
    ]
    return {
        "focus_areas": [base] + signals,
        "keywords": [w for w in re.findall(r"[a-z]+", base.lower()) if len(w) > 3],
        "eligibility_signals": signals,
        "entity_type": "unknown",
        "search_queries": queries,
        "analyzed_with": "heuristic",
    }
