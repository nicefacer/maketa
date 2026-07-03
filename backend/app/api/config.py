from fastapi import APIRouter
from app.core.config import settings

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config")
async def get_config():
    return {
        "CALCOM_LINK": settings.CALCOM_LINK or "",
    }
