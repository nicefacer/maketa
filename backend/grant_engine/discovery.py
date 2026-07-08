"""Discovery orchestrator.

The 'orchestration tool' the admin triggers: fans out to every selected source
concurrently, isolates per-source failures, normalizes + dedups results, applies
the for-profit eligibility filter, ranks against the search focus, and writes the
survivors into the human-review queue.
"""
import asyncio
import uuid
from typing import List, Optional

from grant_engine import store
from grant_engine.eligibility import filter_eligible
from grant_engine.ranking import rank
from grant_engine.sources import REGISTRY, default_source_keys

PER_SOURCE_TIMEOUT = 30.0


async def _run_source(key: str, ctx: dict) -> tuple:
    """Run one source in isolation. Returns (key, opportunities, error)."""
    meta = REGISTRY.get(key)
    if not meta:
        return key, [], "unknown source"
    try:
        opps = await asyncio.wait_for(meta["fetch"](ctx), timeout=PER_SOURCE_TIMEOUT)
        return key, (opps or []), None
    except asyncio.TimeoutError:
        return key, [], "timeout"
    except Exception as e:  # never let one bad source break the run
        return key, [], f"{type(e).__name__}: {e}"


async def run_discovery(search_id: uuid.UUID, query: str, focus_areas: List[str],
                        source_keys: List[str], search_queries: Optional[List[str]] = None) -> dict:
    ctx = {"query": query, "focus_areas": focus_areas, "search_queries": search_queries or []}
    source_keys = source_keys or default_source_keys()

    results = await asyncio.gather(*[_run_source(k, ctx) for k in source_keys])

    per_source, all_opps = {}, []
    for key, opps, error in results:
        per_source[key] = {"count": len(opps), "error": error}
        all_opps.extend(opps)

    # Dedup across sources by stable opportunity_id
    dedup = {}
    for o in all_opps:
        dedup.setdefault(o["opportunity_id"], o)
    unique = list(dedup.values())

    eligible = filter_eligible(unique)
    ranked = rank(eligible, focus_areas, query)

    try:
        queued = await store.upsert_opportunities(ranked)
        await store.finish_search(search_id, found=len(unique), eligible=len(eligible),
                                  queued=queued, per_source=per_source)
    except Exception as e:
        await store.finish_search(search_id, found=len(unique), eligible=len(eligible),
                                  queued=0, per_source=per_source, error=str(e))
        raise

    return {"found": len(unique), "eligible": len(eligible), "queued": queued,
            "per_source": per_source}


async def start_discovery(query: str, focus_areas: List[str],
                          source_keys: Optional[List[str]], created_by: str,
                          search_queries: Optional[List[str]] = None) -> dict:
    """Create the search record and run discovery (call as a background task)."""
    keys = source_keys or default_source_keys()
    search_id = await store.create_search(query, focus_areas, keys, created_by)
    try:
        summary = await run_discovery(search_id, query, focus_areas, keys, search_queries)
    except Exception as e:
        return {"search_id": str(search_id), "error": str(e)}
    return {"search_id": str(search_id), **summary}
