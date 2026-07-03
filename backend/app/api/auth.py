"""
Authentication API endpoints
"""
from fastapi import APIRouter, HTTPException, Depends, Header, status
from pydantic import BaseModel, Field
from typing import Optional, Dict
from app.services.auth_service import AuthService, decode_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=1)
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=1)
    role: str = "user"


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


async def get_current_user(authorization: str = Header(default="")):
    """Dependency to get current user from token"""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.replace("Bearer ", "")
    user = await AuthService.get_current_user(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


async def require_admin(user: Dict = Depends(get_current_user)):
    """Dependency to require admin role"""
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


@router.post("/register")
async def register(req: RegisterRequest):
    result = await AuthService.register(req.email, req.password, req.name, req.role)
    if not result:
        raise HTTPException(status_code=409, detail="Email already registered")
    return result


@router.post("/login")
async def login(req: LoginRequest):
    result = await AuthService.login(req.email, req.password)
    if not result:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return result


@router.get("/me")
async def get_me(user: Dict = Depends(get_current_user)):
    return user
