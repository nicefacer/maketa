"""
Stage 5 - Distribution via self-hosted, open-source Postiz.

Posts rendered videos to a Postiz instance you run yourself (not the hosted SaaS)
using its public API. Channels (TikTok / IG Reels / YT Shorts / FB Reels) are
connected once inside the Postiz UI; their integration ids go in
POSTIZ_INTEGRATION_IDS. Endpoints target the Postiz public API (v2.11.3 as pinned
in the build spec) — verify paths against your running instance if you upgrade.
"""
import os
from typing import List, Dict, Optional
import uuid
import httpx

from video_engine.config import VideoEngineConfig as cfg
from app.core.config import settings


def _base() -> str:
    return (cfg.POSTIZ_API_URL or "").rstrip("/")


def _headers() -> Dict[str, str]:
    # Postiz public API authenticates with the raw API key in the Authorization header.
    return {"Authorization": cfg.POSTIZ_API_KEY}


def _integration_ids() -> List[str]:
    raw = getattr(settings, "POSTIZ_INTEGRATION_IDS", "") or ""
    return [i.strip() for i in raw.split(",") if i.strip()]


async def _upload_media(client: httpx.AsyncClient, video_path: str) -> Optional[Dict]:
    """Upload the rendered file to Postiz; returns the media object ({id, path})."""
    if not os.path.exists(video_path):
        print(f"[postiz] file not found: {video_path}")
        return None
    with open(video_path, "rb") as f:
        files = {"file": (os.path.basename(video_path), f, "video/mp4")}
        resp = await client.post(f"{_base()}/public/v1/upload", headers=_headers(),
                                 files=files, timeout=120)
    if resp.status_code not in (200, 201):
        print(f"[postiz] upload failed HTTP {resp.status_code}: {resp.text[:200]}")
        return None
    data = resp.json()
    # Response may be a single object or a list
    if isinstance(data, list) and data:
        data = data[0]
    return data if isinstance(data, dict) else None


async def distribute_video(project_id: uuid.UUID, video_path: str,
                           title: str, platforms: List[str] = None) -> List[Dict]:
    """Upload + publish the video to every configured Postiz integration.

    Returns a list of per-integration results, each carrying the Postiz post id
    on success so the feedback loop can pull analytics later.
    """
    if not (_base() and cfg.POSTIZ_API_KEY):
        return [{"success": False, "error": "Postiz not configured (POSTIZ_API_URL/POSTIZ_API_KEY)"}]

    integration_ids = _integration_ids()
    if not integration_ids:
        return [{"success": False, "error": "No POSTIZ_INTEGRATION_IDS configured"}]

    results: List[Dict] = []
    try:
        async with httpx.AsyncClient() as client:
            media = await _upload_media(client, video_path)
            if not media:
                return [{"success": False, "error": "media upload failed"}]

            media_ref = {"id": media.get("id"), "path": media.get("path")}

            body = {
                "type": "now",
                "posts": [
                    {
                        "integration": {"id": iid},
                        "value": [{"content": title, "image": [media_ref]}],
                    }
                    for iid in integration_ids
                ],
            }

            resp = await client.post(f"{_base()}/public/v1/posts", headers=_headers(),
                                     json=body, timeout=60)
            if resp.status_code not in (200, 201):
                print(f"[postiz] post failed HTTP {resp.status_code}: {resp.text[:300]}")
                return [{"success": False, "error": f"post HTTP {resp.status_code}"}]

            data = resp.json()
            post_ids = _extract_post_ids(data)
            # Map results back to integrations (best-effort)
            for idx, iid in enumerate(integration_ids):
                results.append({
                    "success": True,
                    "integration": iid,
                    "platform": (platforms[idx] if platforms and idx < len(platforms) else "postiz"),
                    "post_id": post_ids[idx] if idx < len(post_ids) else (post_ids[0] if post_ids else None),
                })
    except Exception as e:
        print(f"[postiz] distribute failed: {e}")
        return [{"success": False, "error": str(e)}]

    return results


def _extract_post_ids(data) -> List[str]:
    ids = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and item.get("id"):
                ids.append(str(item["id"]))
    elif isinstance(data, dict):
        if data.get("id"):
            ids.append(str(data["id"]))
        for key in ("posts", "data"):
            val = data.get(key)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict) and item.get("id"):
                        ids.append(str(item["id"]))
    return ids
