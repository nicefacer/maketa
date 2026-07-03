from fastapi import APIRouter, Query
from app.services.email_verifier import verify_email

router = APIRouter(prefix="/api", tags=["verification"])


@router.post("/verify-email")
async def check_email(email: str = Query(..., description="Email address to verify")):
    result = await verify_email(email)
    return result
