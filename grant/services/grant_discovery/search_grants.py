"""
Stage 2: Grant Discovery (stub)

Pulls opportunities from Grants.gov / SBIR.gov / SAM.gov, filters for
for-profit eligibility, ranks against company_profile.json, and writes
`pending_human_review` rows into Postgres for Stage 3.
"""
import argparse
import json
import os
from datetime import date, datetime, timezone

import httpx
from dotenv import load_dotenv

load_dotenv()

GRANTS_GOV_SEARCH_URL = "https://api.grants.gov/v1/api/search2"
SBIR_GOV_URL = "https://api.www.sbir.gov/public/api/solicitations"
SAM_GOV_ASSISTANCE_URL = "https://api.sam.gov/assistance-listings/v1/search"

FOR_PROFIT_FRIENDLY_APPLICANT_CODES = {"23", "25", "99"}
NONPROFIT_ONLY_HINTS = {"501(c)(3)", "nonprofit only", "institution of higher education only"}


def fetch_grants_gov(keyword: str) -> list[dict]:
    """No auth required for search2. Filter server-side for live postings."""
    resp = httpx.post(
        GRANTS_GOV_SEARCH_URL,
        json={"keyword": keyword, "oppStatuses": "posted|forecasted"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("data", {}).get("oppHits", [])


def fetch_sbir_gov(keyword: str) -> list[dict]:
    """No auth required. No status flag -- date filtering below is the only
    freshness signal available for this source."""
    resp = httpx.get(SBIR_GOV_URL, params={"keyword": keyword, "open": "true"}, timeout=30)
    resp.raise_for_status()
    return resp.json()


def fetch_sam_gov_assistance(api_key: str, **params) -> list[dict]:
    """Requires a free public API key from sam.gov/profile/details. Always
    pass Status=ACTIVE explicitly -- inactive listings come back too if you don't."""
    resp = httpx.get(
        SAM_GOV_ASSISTANCE_URL,
        params={"api_key": api_key, "Status": "ACTIVE", **params},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json().get("assistancelistings", [])


def is_still_open(opportunity: dict) -> bool:
    """Belt-and-suspenders check on top of the server-side filters above --
    a source's own status flag can lag reality."""
    close_date_str = opportunity.get("close_date") or opportunity.get("closeDate")
    if not close_date_str:
        return True
    try:
        close_dt = datetime.fromisoformat(close_date_str).date()
    except ValueError:
        return True
    return close_dt >= date.today()


def reconcile_stale_opportunities(seen_ids_this_run: set[str], max_missed_runs: int) -> None:
    """TODO: for every opportunity_id in Postgres NOT in seen_ids_this_run,
    increment a `missed_runs` counter; once it exceeds max_missed_runs, set
    status='archived' regardless of what the source claims. This is what
    catches scraped sources that never explicitly flag closure."""
    raise NotImplementedError


def load_company_profile() -> dict:
    """TODO: read the latest row from the Postgres `company_profile` table
    (written by Stage 1) instead of a local file, once that table exists."""
    path = os.path.join(os.path.dirname(__file__), "..", "profile_builder", "company_profile.json")
    with open(path) as f:
        return json.load(f)


def filter_for_profit_eligible(opportunities: list[dict]) -> list[dict]:
    """Stage A -- hard filter, rule-based, no LLM call, runs on every result.

    Prefer coded applicant-type fields over free-text parsing wherever the
    source provides them (Grants.gov does: applicantTypes codes). Free-text
    eligibility_text_raw is a fallback for sources that only give prose.
    """
    survivors = []
    for opp in opportunities:
        if not is_still_open(opp):
            continue

        applicant_codes = set(opp.get("applicantTypes", []) or opp.get("applicant_type_codes", []))
        if applicant_codes:
            eligible = bool(applicant_codes & FOR_PROFIT_FRIENDLY_APPLICANT_CODES)
        else:
            text = (opp.get("eligibility_text_raw") or opp.get("description", "")).lower()
            # ambiguous cases (no hint either way) are passed through as
            # "unknown" rather than dropped -- an LLM call or a human glance
            # resolves it later; a rule-based filter should never silently
            # discard something it isn't sure about.
            eligible = not any(hint in text for hint in NONPROFIT_ONLY_HINTS)

        opp["eligible_for_for_profit"] = eligible
        if eligible:
            survivors.append(opp)
    return survivors


def rank_against_profile(opportunities: list[dict], profile: dict, top_n: int = 20) -> list[dict]:
    """Stage B -- semantic rank, only on what survived Stage A.

    1. Embed profile summary + focus_areas and each opportunity description
       with the SAME embedding model (mixing models breaks cosine similarity).
    2. Cosine-similarity sort, keep the top `top_n`.
    3. LLM re-rank pass on just those `top_n` -- one structured call each,
       returning {relevance_score, rationale, confidence}. This is the only
       point where LLM tokens are spent, deliberately, to keep cost bounded
       regardless of how many thousand opportunities Stage A let through.
    """
    # TODO: swap in your embedding client of choice (voyage-3, text-embedding-3-small,
    # or a local sentence-transformers model if you want $0 marginal cost here).
    query_text = profile.get("summary", "") + " " + " ".join(profile.get("focus_areas", []))
    query_embedding = embed(query_text)  # TODO: implement embed()

    scored = []
    for opp in opportunities:
        opp_embedding = embed(opp.get("description_raw") or opp.get("description", ""))
        opp["match_score"] = cosine_similarity(query_embedding, opp_embedding)  # TODO: implement
        scored.append(opp)

    scored.sort(key=lambda o: o["match_score"], reverse=True)
    shortlist = scored[:top_n]

    for opp in shortlist:
        # TODO: single structured-output LLM call using MODEL_EXTRACTION_AND_RANKING,
        # returning JSON {relevance_score: float, rationale: str, confidence: float}.
        # Anything with confidence below ~0.6 should be tagged "borderline" in
        # human_notes rather than presented as a strong match.
        opp["match_rationale"] = None  # placeholder for the LLM-written explanation
        opp["match_confidence"] = None

    return shortlist


def embed(text: str) -> list[float]:
    raise NotImplementedError


def cosine_similarity(a: list[float], b: list[float]) -> float:
    raise NotImplementedError


def write_to_review_queue(ranked_opportunities: list[dict]) -> None:
    """TODO: upsert into Postgres `opportunities` table with
    status='pending_human_review', matching schemas/opportunity.schema.json."""
    raise NotImplementedError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", default="grants_gov,sbir_gov")
    args = parser.parse_args()

    profile = load_company_profile()
    keyword = " ".join(profile.get("focus_areas", []))[:200]

    all_opportunities = []
    if "grants_gov" in args.sources:
        all_opportunities += fetch_grants_gov(keyword)
    if "sbir_gov" in args.sources:
        all_opportunities += fetch_sbir_gov(keyword)
    if "sam_gov" in args.sources:
        all_opportunities += fetch_sam_gov_assistance(os.getenv("SAM_GOV_API_KEY", ""))

    eligible = filter_for_profit_eligible(all_opportunities)
    ranked = rank_against_profile(eligible, profile)
    write_to_review_queue(ranked)

    print(f"Found {len(all_opportunities)}, eligible {len(eligible)}, queued {len(ranked)}")


if __name__ == "__main__":
    main()
