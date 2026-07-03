from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.database import db
from app.api import projects, replies, metrics, verification, config as config_router, videos, social, leads, tracking, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    # Startup
    try:
        await db.connect()
        app.state.db_connected = True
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

# Include routers
app.include_router(projects.router)
app.include_router(replies.router)
app.include_router(metrics.router)
app.include_router(verification.router)
app.include_router(config_router.router)
app.include_router(videos.project_router)
app.include_router(videos.global_router)
app.include_router(social.router)
app.include_router(leads.router)
app.include_router(tracking.router)
app.include_router(auth.router)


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
