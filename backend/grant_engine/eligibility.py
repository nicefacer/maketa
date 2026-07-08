"""For-profit eligibility filter (hard filter, no LLM), per the README.

A source may already set eligible_for_for_profit (Grants.gov codes, SBIR=True,
crypto/OSS programs=True). When it's unknown (None), we fall back to text hints.
Ambiguous cases pass through as eligible=None (surfaced to the human) rather than
being silently dropped.
"""
import re

_NONPROFIT_ONLY = re.compile(
    r"501\(c\)\(3\)\s*only|nonprofit\s*only|non-profit\s*only|"
    r"institutions? of higher education only|must be a nonprofit|"
    r"tax-exempt organizations only|government entities only",
    re.I,
)
_FORPROFIT_OK = re.compile(
    r"for-profit|for profit|small business|startups?|companies|llc|"
    r"individuals?|founders?|builders?|teams?|any organization|open to all",
    re.I,
)


def classify_eligibility(opp: dict) -> dict:
    """Set eligible_for_for_profit if unknown; return opp."""
    if opp.get("eligible_for_for_profit") is not None:
        return opp
    text = " ".join([
        opp.get("eligibility_text_raw") or "",
        opp.get("description_raw") or "",
    ]).lower()
    if _NONPROFIT_ONLY.search(text):
        opp["eligible_for_for_profit"] = False
    elif _FORPROFIT_OK.search(text):
        opp["eligible_for_for_profit"] = True
    else:
        opp["eligible_for_for_profit"] = None  # unknown -> human decides
    return opp


def filter_eligible(opportunities: list) -> list:
    """Drop only the ones explicitly nonprofit-only; keep True and unknown."""
    kept = []
    for opp in opportunities:
        classify_eligibility(opp)
        if opp["eligible_for_for_profit"] is not False:
            kept.append(opp)
    return kept
