"""
Daily engine counters for the video pipeline (Tier 3, item 8).

Backs per-platform posting limits and API/cost caps using the engine_counters
table (date, key, count). All counts reset by date.
"""
from datetime import date
from app.core.database import db
from app.core.config import settings


async def get_count(key: str, on: date = None) -> int:
    on = on or date.today()
    row = await db.fetchrow(
        "SELECT count FROM engine_counters WHERE date = $1 AND key = $2", on, key)
    return row["count"] if row else 0


async def incr(key: str, by: int = 1, on: date = None) -> int:
    on = on or date.today()
    row = await db.fetchrow(
        """INSERT INTO engine_counters (date, key, count) VALUES ($1, $2, $3)
           ON CONFLICT (date, key) DO UPDATE SET count = engine_counters.count + $3
           RETURNING count""",
        on, key, by,
    )
    return row["count"]


async def under_cap(key: str, cap: int) -> bool:
    """True if the counter for `key` is still below `cap` today."""
    if cap <= 0:
        return True  # 0/negative cap = unlimited
    return (await get_count(key)) < cap


# ── Convenience wrappers used by the orchestrator ────────────

async def can_generate_script() -> bool:
    return await under_cap("script_generations", settings.MAX_SCRIPT_GENERATIONS_PER_DAY)


async def record_script_generation() -> int:
    return await incr("script_generations")


async def can_post_to_platform(platform: str) -> bool:
    return await under_cap(f"posts:{platform}", settings.MAX_VIDEO_POSTS_PER_PLATFORM_PER_DAY)


async def record_post(platform: str) -> int:
    return await incr(f"posts:{platform}")
