"""
Standalone grant/funding discovery API.

Admin clicks "search for funding opportunities" -> POST /api/grants/search kicks the
orchestrator (grant_engine.discovery) which fans out to all sources and fills the
review queue. The UI then lists ranked opportunities and lets a human approve/reject.
"""
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict
import uuid

from app.api.auth import get_current_user, require_admin
from grant_engine import store
from grant_engine.discovery import run_discovery
from grant_engine.sources import REGISTRY, default_source_keys

router = APIRouter(prefix="/api/grants", tags=["grants"])


class SearchRequest(BaseModel):
    request: Optional[str] = ""          # natural-language ask (analyzed by LLM)
    query: Optional[str] = ""
    focus_areas: Optional[List[str]] = None
    sources: Optional[List[str]] = None


class UpdateRequest(BaseModel):
    status: Optional[str] = None
    human_notes: Optional[str] = None


@router.get("/sources")
async def list_sources(_: Dict = Depends(get_current_user)):
    return [{"key": k, "label": v["label"], "kind": v["kind"]} for k, v in REGISTRY.items()]


@router.post("/search", status_code=202)
async def search(req: SearchRequest, background: BackgroundTasks,
                 user: Dict = Depends(require_admin)):
    """Trigger a discovery run (admin only). Returns immediately; poll the queue.

    If `request` (natural language) is given, an LLM analyzes it into focus areas,
    eligibility signals, and open-web search queries first.
    """
    analysis = None
    search_queries = None
    if (req.request or "").strip():
        from grant_engine.request_analyzer import analyze_request
        analysis = await analyze_request(req.request)
        query = req.request
        focus = analysis.get("focus_areas") or req.focus_areas or [req.request]
        search_queries = analysis.get("search_queries")
    else:
        query = req.query or ""
        focus = req.focus_areas or ([req.query] if req.query else ["software", "open source", "web3"])

    keys = req.sources or default_source_keys()
    invalid = [k for k in keys if k not in REGISTRY]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Unknown sources: {invalid}")

    search_id = await store.create_search(query, focus, keys, user.get("email", ""))
    background.add_task(run_discovery, search_id, query, focus, keys, search_queries)
    return {"search_id": str(search_id), "status": "running", "sources": keys, "analysis": analysis}


@router.get("")
async def list_grants(status: Optional[str] = None, source: Optional[str] = None,
                      limit: int = 100, _: Dict = Depends(get_current_user)):
    return await store.list_opportunities(status=status, source=source, limit=limit)


@router.get("/searches/latest")
async def latest_search(_: Dict = Depends(get_current_user)):
    return await store.latest_search() or {}


@router.get("/{opportunity_id}/detail")
async def opportunity_detail(opportunity_id: str, refresh: bool = False,
                             _: Dict = Depends(get_current_user)):
    """Deep analysis of one opportunity: about, requirements, eligibility, our fit,
    what the grantor wants, deadline, and the fetched page. Cached after first run."""
    opp = await store.get_opportunity(opportunity_id)
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    if opp.get("detail") and not refresh:
        return opp["detail"]

    from grant_engine.analysis import analyze_opportunity
    detail = await analyze_opportunity(opp)
    await store.save_detail(opportunity_id, detail)
    return detail


@router.put("/{opportunity_id}")
async def update_grant(opportunity_id: str, req: UpdateRequest,
                       _: Dict = Depends(require_admin)):
    allowed = {"pending_human_review", "rejected_by_human", "approved_for_application",
               "next_round_watch", "discovered"}
    if req.status and req.status not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {sorted(allowed)}")
    updated = await store.update_opportunity(opportunity_id, req.status, req.human_notes)
    if not updated:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    return updated
