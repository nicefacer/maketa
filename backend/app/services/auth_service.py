"""
Authentication service: register, login, token management
"""
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict
import bcrypt
import jwt
from app.core.config import settings
from app.core.database import db


JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Optional[Dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


class AuthService:
    @staticmethod
    async def register(email: str, password: str, name: str) -> Optional[Dict]:
        """Register a user. The role is decided server-side (never client-supplied):
        the very first account becomes admin; everyone after is a standard user."""
        existing = await db.fetchrow("SELECT id FROM users WHERE email = $1", email)
        if existing:
            return None

        user_count = await db.fetchval("SELECT COUNT(*) FROM users")
        role = "admin" if (user_count or 0) == 0 else "user"

        user_id = uuid.uuid4()
        hashed = hash_password(password)
        await db.execute(
            "INSERT INTO users (id, email, password_hash, name, role) VALUES ($1, $2, $3, $4, $5)",
            user_id, email, hashed, name, role
        )
        token = create_token(str(user_id), email, role)
        return {"user_id": str(user_id), "email": email, "name": name, "role": role, "token": token}

    @staticmethod
    async def ensure_bootstrap_admin(email: str, password: str, name: str = "Admin") -> None:
        """Create/promote the configured admin on startup if credentials are provided."""
        if not email or not password:
            return
        user = await db.fetchrow("SELECT id, role FROM users WHERE email = $1", email)
        if user is None:
            await db.execute(
                "INSERT INTO users (id, email, password_hash, name, role) VALUES ($1, $2, $3, $4, 'admin')",
                uuid.uuid4(), email, hash_password(password), name
            )
        elif user['role'] != 'admin':
            await db.execute("UPDATE users SET role = 'admin' WHERE id = $1", user['id'])

    @staticmethod
    async def login(email: str, password: str) -> Optional[Dict]:
        user = await db.fetchrow("SELECT * FROM users WHERE email = $1", email)
        if not user:
            return None

        if not verify_password(password, user['password_hash']):
            return None

        token = create_token(str(user['id']), user['email'], user['role'])
        return {
            "user_id": str(user['id']),
            "email": user['email'],
            "name": user['name'],
            "role": user['role'],
            "token": token,
        }

    @staticmethod
    async def get_current_user(token: str) -> Optional[Dict]:
        payload = decode_token(token)
        if not payload:
            return None
        return {
            "user_id": payload["sub"],
            "email": payload["email"],
            "role": payload["role"],
        }

    @staticmethod
    def require_admin(payload: Dict):
        return payload.get("role") == "admin"
