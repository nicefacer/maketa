"""
Stage 4 - B-roll footage fetcher
Uses Pexels API free tier to download matching stock clips
"""
import os
import httpx
from typing import List
from video_engine.config import VideoEngineConfig as cfg


async def fetch_broll(keywords: List[str], count: int = 4) -> List[str]:
    """
    Download stock video clips from Pexels matching the script keywords.
    Returns list of local file paths.
    """
    if not cfg.PEXELS_API_KEY:
        print("[fetch_broll] Pexels API key not configured")
        return []

    os.makedirs(cfg.BROLL_DIR, exist_ok=True)
    downloaded = []

    try:
        async with httpx.AsyncClient() as client:
            for keyword in keywords[:3]:
                url = f"https://api.pexels.com/videos/search?query={keyword}&per_page={count}"
                resp = await client.get(
                    url,
                    headers={"Authorization": cfg.PEXELS_API_KEY},
                    timeout=15,
                )

                if resp.status_code != 200:
                    continue

                data = resp.json()
                for video in data.get("videos", [])[:2]:
                    # Find the highest quality download with small resolution
                    for file in video.get("video_files", []):
                        if file.get("width") and file["width"] <= 640:
                            file_url = file["link"]
                            ext = file.get("file_type", "mp4").split("/")[-1] or "mp4"
                            local_path = os.path.join(
                                cfg.BROLL_DIR,
                                f"broll_{video['id']}_{keyword}.{ext}"
                            )

                            dl_resp = await client.get(file_url, timeout=30)
                            if dl_resp.status_code == 200:
                                with open(local_path, "wb") as f:
                                    f.write(dl_resp.content)
                                downloaded.append(local_path)
                            break
                    if len(downloaded) >= count:
                        break

                if len(downloaded) >= count:
                    break

    except Exception as e:
        print(f"[fetch_broll] Failed: {e}")

    return downloaded
