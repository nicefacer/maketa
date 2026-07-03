from fastapi import APIRouter, HTTPException
from typing import List, Dict
import uuid
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/api", tags=["metrics"])


@router.get("/projects/{project_id}/metrics", response_model=Dict)
async def get_project_metrics(project_id: uuid.UUID):
    """Get project metrics"""
    return await MetricsService.get_project_metrics(project_id)


@router.get("/projects/{project_id}/metrics/by-source", response_model=List[Dict])
async def get_source_metrics(project_id: uuid.UUID):
    """
    Get metrics broken down by source
    CRITICAL: This must show where users who clicked came from
    """
    return await MetricsService.get_source_metrics(project_id)


@router.get("/projects/{project_id}/metrics/timeline", response_model=List[Dict])
async def get_timeline_metrics(project_id: uuid.UUID, days: int = 30):
    """Get timeline data for the last N days"""
    return await MetricsService.get_timeline_metrics(project_id, days)


@router.get("/dashboard", response_model=Dict)
async def get_global_dashboard():
    """Get global dashboard metrics"""
    return await MetricsService.get_global_dashboard()
