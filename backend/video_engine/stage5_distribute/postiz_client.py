"""
Stage 5 - Distribution
Posts rendered videos using per-project connected social accounts.
No shared Postiz instance needed — each project has its own credentials.
"""
from typing import List, Optional, Dict
import uuid
from app.services.social_service import SocialService


async def distribute_video(project_id: uuid.UUID, video_path: str,
                            title: str, platforms: List[str] = None) -> List[Dict]:
    """
    Post a rendered video to all social accounts connected to this project.
    This is the replacement for the old Postiz-based distribution.
    """
    results = await SocialService.post_video(project_id, video_path, title, platforms)
    return results


async def get_connected_platforms(project_id: uuid.UUID) -> List[str]:
    """Get list of platform names connected to this project"""
    accounts = await SocialService.get_accounts(project_id)
    return [a.platform for a in accounts]
