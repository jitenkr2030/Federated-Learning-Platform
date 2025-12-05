"""
Health check endpoints
"""
from fastapi import APIRouter, Depends
from datetime import datetime
import logging

router = APIRouter()
logger = logging.getLogger("coordinator.health")


@router.get("/health")
async def health_check():
    """Basic health check"""
    return {
        "status": "healthy",
        "service": "fl-coordinator",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/ready")
async def readiness_check():
    """Readiness probe for Kubernetes"""
    # Add checks for dependencies (database, redis, etc.)
    return {
        "status": "ready",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/live")
async def liveness_check():
    """Liveness probe for Kubernetes"""
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat()
    }
