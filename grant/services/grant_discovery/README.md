# Stage 2 — Grant / Funding Discovery

Pulls opportunities from Grants.gov, SBIR.gov, and SAM.gov Assistance Listings,
runs the for-profit eligibility filter, embeds + ranks against
`company_profile.json`, and writes results into the `opportunities` Postgres
table with `status = "pending_human_review"` for anything above the score
threshold.

## Libraries
- `dlt` (data load tool) — has a ready-made Grants.gov source, handles
  pagination/schema evolution: `pip install "dlt[workspace]"`
- `httpx` for the SBIR.gov and SAM.gov calls (both are plain REST/JSON)
- `chromadb` or `qdrant-client` for the embedding match against
  `company_profile.json`
- `crawl4ai` / `playwright` for any state or foundation source that has no API
  (write one small scraper module per source, same pattern as your SportyBet
  scraping work)

## Data sources reference
| Source | Endpoint | Auth |
|---|---|---|
| Grants.gov search | `https://api.grants.gov/v1/api/search2` (POST) | none |
| Grants.gov opportunity detail | `fetchOpportunity` | none |
| SBIR.gov solicitations | `https://api.www.sbir.gov/public/api/solicitations` | none |
| SAM.gov Assistance Listings | `https://api.sam.gov/assistance-listings/v1/search` | free API key from sam.gov/profile/details |

## Run
```bash
pip install -r requirements.txt
python search_grants.py --sources grants_gov,sbir_gov
```

## Notes for the dev team
- Do the eligibility filter (`eligible_for_for_profit`) as a **hard filter
  before** the vector similarity ranking, not after — otherwise a great
  semantic match that the org can't legally apply to still shows up in the
  human's queue and wastes their time.
- Two-stage ranking keeps LLM cost down: cheap cosine-similarity over all
  opportunities first, then only send the top ~20 to the LLM for the
  `match_rationale` sentence and a final relevance re-rank.
- Track `first_seen_at` so a scheduled re-run only surfaces genuinely new
  postings to the human queue, not the same 40 opportunities every week.
