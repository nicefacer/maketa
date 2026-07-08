"""Postgres persistence for the grant engine (uses the app's shared pool).

Note: the shared pool registers a jsonb codec (encoder=json.dumps), so jsonb
params must be passed as raw Python objects (list/dict), NOT pre-serialized.
"""
import uuid
from typing import List, Optional

from app.core.database import db


async def upsert_opportunities(opps: List[dict]) -> int:
    """Insert new opportunities; refresh last_seen_at + score on existing ones.
    Never downgrades a human-set status. Returns count of NEW rows queued."""
    new_count = 0
    for o in opps:
        row = await db.fetchrow(
            """INSERT INTO grant_opportunities
                 (opportunity_id, source, source_kind, title, funder, url,
                  description_raw, posted_date, close_date, award_floor, award_ceiling,
                  eligibility_text_raw, eligible_for_for_profit, match_score,
                  match_rationale, tags, status)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,'pending_human_review')
               ON CONFLICT (opportunity_id) DO UPDATE SET
                 last_seen_at = now(),
                 match_score = GREATEST(grant_opportunities.match_score, EXCLUDED.match_score),
                 eligible_for_for_profit = COALESCE(EXCLUDED.eligible_for_for_profit, grant_opportunities.eligible_for_for_profit)
               RETURNING (xmax = 0) AS inserted""",
            o["opportunity_id"], o["source"], o.get("source_kind", "other"),
            o["title"], o.get("funder"), o.get("url"), o.get("description_raw"),
            o.get("posted_date"), o.get("close_date"), o.get("award_floor"),
            o.get("award_ceiling"), o.get("eligibility_text_raw"),
            o.get("eligible_for_for_profit"), o.get("match_score", 0),
            o.get("match_rationale"), o.get("tags", []),
        )
        if row and row["inserted"]:
            new_count += 1
    return new_count


async def create_search(query: str, focus_areas: List[str], sources: List[str],
                        created_by: str) -> uuid.UUID:
    row = await db.fetchrow(
        """INSERT INTO grant_searches (query, focus_areas, sources, created_by, status)
           VALUES ($1, $2, $3, $4, 'running') RETURNING id""",
        query, focus_areas, sources, created_by,
    )
    return row["id"]


async def finish_search(search_id: uuid.UUID, found: int, eligible: int, queued: int,
                        per_source: dict, error: Optional[str] = None):
    await db.execute(
        """UPDATE grant_searches SET status = $2, found = $3, eligible = $4,
             queued = $5, per_source = $6, error = $7, finished_at = now()
           WHERE id = $1""",
        search_id, "failed" if error else "done", found, eligible, queued,
        per_source, error,
    )


async def list_opportunities(status: Optional[str] = None, source: Optional[str] = None,
                             limit: int = 100) -> List[dict]:
    clauses, args = [], []
    if status:
        args.append(status); clauses.append(f"status = ${len(args)}")
    if source:
        args.append(source); clauses.append(f"source = ${len(args)}")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    args.append(limit)
    rows = await db.fetch(
        f"""SELECT * FROM grant_opportunities {where}
            ORDER BY match_score DESC, first_seen_at DESC LIMIT ${len(args)}""",
        *args,
    )
    return [dict(r) for r in rows]


async def update_opportunity(opportunity_id: str, status: Optional[str] = None,
                             human_notes: Optional[str] = None) -> Optional[dict]:
    sets, args = [], []
    if status:
        args.append(status); sets.append(f"status = ${len(args)}")
    if human_notes is not None:
        args.append(human_notes); sets.append(f"human_notes = ${len(args)}")
    if not sets:
        return None
    args.append(opportunity_id)
    row = await db.fetchrow(
        f"UPDATE grant_opportunities SET {', '.join(sets)} WHERE opportunity_id = ${len(args)} RETURNING *",
        *args,
    )
    return dict(row) if row else None


async def latest_search() -> Optional[dict]:
    row = await db.fetchrow("SELECT * FROM grant_searches ORDER BY created_at DESC LIMIT 1")
    return dict(row) if row else None


async def get_opportunity(opportunity_id: str) -> Optional[dict]:
    row = await db.fetchrow("SELECT * FROM grant_opportunities WHERE opportunity_id = $1", opportunity_id)
    return dict(row) if row else None


async def save_detail(opportunity_id: str, detail: dict) -> None:
    # detail is a plain dict -> jsonb (pool codec encodes it; do NOT json.dumps)
    await db.execute(
        "UPDATE grant_opportunities SET detail = $2, detail_at = now() WHERE opportunity_id = $1",
        opportunity_id, detail,
    )
