"""
Stage 6 - Feedback loop
Pulls video performance analytics from Postiz back into performance table
"""
from typing import List, Optional
from video_engine.config import VideoEngineConfig as cfg
from app.core.database import db
import httpx


async def pull_performance_for_video(video_id: int, postiz_post_id: str) -> dict:
    """
    Pull view/engagement stats from Postiz for a single video.
    Returns dict with platform stats, or empty dict on failure.
    """
    if not cfg.POSTIZ_API_URL or not cfg.POSTIZ_API_KEY:
        return {}

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{cfg.POSTIZ_API_URL}/api/v1/posts/{postiz_post_id}/analytics",
                headers={"Authorization": f"Bearer {cfg.POSTIZ_API_KEY}"},
                timeout=15,
            )

            if resp.status_code != 200:
                return {}

            data = resp.json()
            platforms = data.get("platforms", [])

            for platform_data in platforms:
                platform = platform_data.get("platform", "unknown")
                stats = platform_data.get("stats", {})

                await db.execute(
                    """INSERT INTO video_performance
                       (video_id, platform, views, likes, comments, shares, ctr, pulled_at)
                       VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())""",
                    video_id,
                    platform,
                    stats.get("views", 0),
                    stats.get("likes", 0),
                    stats.get("comments", 0),
                    stats.get("shares", 0),
                    stats.get("ctr", 0.0),
                )

            return data

    except Exception as e:
        print(f"[feedback] Failed to pull analytics for video {video_id}: {e}")
        return {}


async def pull_all_performance() -> List[dict]:
    """
    Pull performance for all posted videos that don't have recent analytics.
    """
    results = []

    try:
        rows = await db.fetch("""
            SELECT v.id, v.postiz_post_id
            FROM videos v
            WHERE v.postiz_post_id IS NOT NULL
              AND v.status = 'posted'
        """)

        for row in rows:
            data = await pull_performance_for_video(row["id"], row["postiz_post_id"])
            if data:
                results.append({"video_id": row["id"], "data": data})

    except Exception as e:
        print(f"[feedback] pull_all_performance failed: {e}")

    return results
