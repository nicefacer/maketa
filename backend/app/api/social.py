"""
Social distribution API — Postiz only.

Video distribution runs through the self-hosted Postiz instance (see
video_engine/stage5_distribute/postiz_client). The previous browser-automation
flow (per-project username/password login) has been removed. This router exposes
a single admin diagnostic to verify the Postiz round-trip.
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Optional
import uuid
from app.api.auth import require_admin

router = APIRouter(prefix="/api/projects/{project_id}/social", tags=["social"])


@router.post("/test-post")
async def test_post_via_postiz(project_id: uuid.UUID, video_id: Optional[int] = None,
                              _: Dict = Depends(require_admin)):
    """Fire ONE video through self-hosted Postiz synchronously and return the raw
    round-trip result (upload → publish → post id). Admin-only diagnostic to confirm
    the Postiz integration before trusting the nightly pipeline.

    Uses the given video_id, or the project's most recent rendered video if omitted.
    """
    from app.core.database import db
    from app.core.config import settings
    from video_engine.stage5_distribute.postiz_client import distribute_video

    # Preflight: is Postiz configured at all?
    missing = [k for k, v in {
        "POSTIZ_API_URL": settings.POSTIZ_API_URL,
        "POSTIZ_API_KEY": settings.POSTIZ_API_KEY,
        "POSTIZ_INTEGRATION_IDS": settings.POSTIZ_INTEGRATION_IDS,
    }.items() if not v]
    if missing:
        raise HTTPException(status_code=400, detail=f"Postiz not configured: missing {', '.join(missing)}")

    if video_id is not None:
        row = await db.fetchrow(
            "SELECT * FROM videos WHERE id = $1 AND project_id = $2", video_id, project_id)
    else:
        row = await db.fetchrow(
            """SELECT * FROM videos WHERE project_id = $1 AND video_path IS NOT NULL
               ORDER BY created_at DESC LIMIT 1""", project_id)
    if not row:
        raise HTTPException(status_code=404, detail="No rendered video found for this project")
    if not row["video_path"]:
        raise HTTPException(status_code=400, detail="Video has no rendered file")

    project = await db.fetchrow("SELECT target_platforms FROM projects WHERE id = $1", project_id)
    platforms = [p.strip() for p in (project["target_platforms"] or "").split(",") if p.strip()]

    results = await distribute_video(project_id, row["video_path"], row["title"] or "Test post", platforms)
    ok = [r for r in results if r.get("success")]
    post_id = next((r.get("post_id") for r in ok if r.get("post_id")), None)

    if post_id:
        await db.execute(
            "UPDATE videos SET status = 'posted', posted_at = NOW(), postiz_post_id = $2 WHERE id = $1",
            row["id"], post_id
        )

    return {
        "video_id": row["id"],
        "posted": bool(ok),
        "postiz_post_id": post_id,
        "results": results,
        "hint": "If posted, check GET .../videos/{id}/performance after Postiz syncs analytics."
        if post_id else "No successful post — see 'results' for the Postiz error.",
    }
