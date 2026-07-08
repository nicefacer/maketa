from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.database import db
from app.api import projects, replies, metrics, verification, config as config_router, videos, social, leads, tracking, auth, grants
from app.api.auth import get_current_user
from app.services.auth_service import AuthService


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    # Startup
    try:
        await db.connect()
        app.state.db_connected = True
        # Bootstrap the configured admin account if provided
        try:
            await AuthService.ensure_bootstrap_admin(
                settings.ADMIN_EMAIL, settings.ADMIN_PASSWORD
            )
        except Exception as e:
            print(f"Warning: admin bootstrap skipped ({e})")
    except Exception as e:
        print(f"Warning: Database connection failed ({e}). Running without database.")
        app.state.db_connected = False
    yield
    # Shutdown
    if getattr(app.state, "db_connected", False):
        await db.disconnect()


app = FastAPI(
    title="S8 Outreach Engine",
    description="Automated lead generation and email outreach platform",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public routers (no auth): login/register, and the tracking/webhook/unsubscribe
# endpoints that recipients and email providers hit without a token.
app.include_router(auth.router)
app.include_router(tracking.router)

# Authenticated routers — every request must carry a valid bearer token.
auth_dep = [Depends(get_current_user)]
app.include_router(projects.router, dependencies=auth_dep)
app.include_router(replies.router, dependencies=auth_dep)
app.include_router(metrics.router, dependencies=auth_dep)
app.include_router(verification.router, dependencies=auth_dep)
app.include_router(config_router.router, dependencies=auth_dep)
app.include_router(videos.project_router, dependencies=auth_dep)
app.include_router(videos.global_router, dependencies=auth_dep)
app.include_router(social.router, dependencies=auth_dep)
app.include_router(leads.router, dependencies=auth_dep)
app.include_router(grants.router)  # grant engine handles its own auth per-route


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "S8 Outreach Engine API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}
