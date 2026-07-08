"""
Stage error handling for the video pipeline (Tier 2, item 5).

Instead of silently returning None, stages funnel failures here: the error is
written to error_logs (so it shows in the Error Log viewer) and the video row is
marked failed with the stage + reason.
"""
from app.core.database import db


async def mark_video_failed(video_id: int, stage: str, reason: str, project_id=None):
    """Mark a video failed at a stage and log the error."""
    try:
        await db.execute(
            "UPDATE videos SET status = 'failed', failed_stage = $2, failure_reason = $3 WHERE id = $1",
            video_id, stage, reason[:2000],
        )
    except Exception as e:
        print(f"[video errors] could not mark video {video_id} failed: {e}")

    await log_stage_error(stage, reason, project_id=project_id, video_id=video_id)


async def log_stage_error(stage: str, reason: str, severity: str = "medium",
                          project_id=None, video_id=None):
    ctx = {"stage": stage}
    if project_id is not None:
        ctx["project_id"] = str(project_id)
    if video_id is not None:
        ctx["video_id"] = video_id
    try:
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            f"video_{stage}_failed", reason[:2000], severity, ctx,
        )
    except Exception as e:
        print(f"[video errors] could not log stage error: {e}")
