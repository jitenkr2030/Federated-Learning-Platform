"""
Admin API endpoints for platform management
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from uuid import UUID
import logging

from ..db.database import get_db
from ..db.models import (
    FLConsortium, FLClient, FLModel, FLRound,
    AuditLog, DPPrivacyLedger, ClientStatus, RoundStatus
)
from ..core.security import verify_token, require_permission
from ..core.config import settings

logger = logging.getLogger("coordinator.admin")
router = APIRouter()


class ConsortiumCreate(BaseModel):
    """Request to create a new consortium"""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    settings: Dict[str, Any] = {}
    dp_enabled: bool = True
    dp_epsilon: float = Field(default=1.0, ge=0.1, le=100.0)
    dp_delta: float = Field(default=1e-5, ge=1e-10, le=1e-2)
    secure_agg_type: str = Field(default="mpc", pattern="^(mpc|tee)$")
    billing_tier: str = Field(default="standard")


class ConsortiumResponse(BaseModel):
    """Response for consortium operations"""
    id: UUID
    name: str
    description: Optional[str]
    settings: Dict[str, Any]
    dp_enabled: bool
    dp_epsilon: float
    dp_delta: float
    secure_agg_type: str
    billing_tier: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class PlatformStats(BaseModel):
    """Platform-wide statistics"""
    total_consortiums: int
    total_clients: int
    active_clients: int
    total_models: int
    total_rounds: int
    completed_rounds: int
    total_samples_processed: int


class AuditLogEntry(BaseModel):
    """Audit log entry"""
    id: UUID
    event_type: str
    event_action: str
    actor_type: Optional[str]
    actor_id: Optional[str]
    resource_type: Optional[str]
    resource_id: Optional[str]
    details: Dict[str, Any]
    created_at: datetime


# Consortium endpoints
@router.post("/consortiums", response_model=ConsortiumResponse)
async def create_consortium(
    request: ConsortiumCreate,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))  # Admin only
):
    """Create a new consortium"""
    
    # Check for duplicate name
    result = await db.execute(
        select(FLConsortium).where(FLConsortium.name == request.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail=f"Consortium '{request.name}' already exists"
        )
    
    consortium = FLConsortium(
        name=request.name,
        description=request.description,
        settings=request.settings,
        dp_enabled=request.dp_enabled,
        dp_epsilon=request.dp_epsilon,
        dp_delta=request.dp_delta,
        secure_agg_type=request.secure_agg_type,
        billing_tier=request.billing_tier
    )
    
    db.add(consortium)
    await db.flush()
    
    logger.info(f"Created consortium {consortium.id}: {request.name}")
    
    return ConsortiumResponse(
        id=consortium.id,
        name=consortium.name,
        description=consortium.description,
        settings=consortium.settings or {},
        dp_enabled=consortium.dp_enabled,
        dp_epsilon=consortium.dp_epsilon,
        dp_delta=consortium.dp_delta,
        secure_agg_type=consortium.secure_agg_type,
        billing_tier=consortium.billing_tier,
        created_at=consortium.created_at
    )


@router.get("/consortiums", response_model=List[ConsortiumResponse])
async def list_consortiums(
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))
):
    """List all consortiums"""
    result = await db.execute(
        select(FLConsortium)
        .order_by(FLConsortium.created_at.desc())
        .limit(limit).offset(offset)
    )
    consortiums = result.scalars().all()
    
    return [
        ConsortiumResponse(
            id=c.id,
            name=c.name,
            description=c.description,
            settings=c.settings or {},
            dp_enabled=c.dp_enabled,
            dp_epsilon=c.dp_epsilon,
            dp_delta=c.dp_delta,
            secure_agg_type=c.secure_agg_type,
            billing_tier=c.billing_tier,
            created_at=c.created_at
        )
        for c in consortiums
    ]


@router.get("/consortiums/{consortium_id}", response_model=ConsortiumResponse)
async def get_consortium(
    consortium_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))
):
    """Get consortium details"""
    consortium = await db.get(FLConsortium, consortium_id)
    if not consortium:
        raise HTTPException(status_code=404, detail="Consortium not found")
    
    return ConsortiumResponse(
        id=consortium.id,
        name=consortium.name,
        description=consortium.description,
        settings=consortium.settings or {},
        dp_enabled=consortium.dp_enabled,
        dp_epsilon=consortium.dp_epsilon,
        dp_delta=consortium.dp_delta,
        secure_agg_type=consortium.secure_agg_type,
        billing_tier=consortium.billing_tier,
        created_at=consortium.created_at
    )


# Platform statistics
@router.get("/stats", response_model=PlatformStats)
async def get_platform_stats(
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))
):
    """Get platform-wide statistics"""
    
    # Count consortiums
    result = await db.execute(select(func.count(FLConsortium.id)))
    total_consortiums = result.scalar() or 0
    
    # Count clients
    result = await db.execute(select(func.count(FLClient.id)))
    total_clients = result.scalar() or 0
    
    result = await db.execute(
        select(func.count(FLClient.id))
        .where(FLClient.status == ClientStatus.ACTIVE)
    )
    active_clients = result.scalar() or 0
    
    # Count models
    result = await db.execute(select(func.count(FLModel.id)))
    total_models = result.scalar() or 0
    
    # Count rounds
    result = await db.execute(select(func.count(FLRound.id)))
    total_rounds = result.scalar() or 0
    
    result = await db.execute(
        select(func.count(FLRound.id))
        .where(FLRound.status == RoundStatus.COMPLETED)
    )
    completed_rounds = result.scalar() or 0
    
    # Total samples
    result = await db.execute(select(func.sum(FLRound.total_samples)))
    total_samples = result.scalar() or 0
    
    return PlatformStats(
        total_consortiums=total_consortiums,
        total_clients=total_clients,
        active_clients=active_clients,
        total_models=total_models,
        total_rounds=total_rounds,
        completed_rounds=completed_rounds,
        total_samples_processed=total_samples
    )


@router.get("/stats/consortium/{consortium_id}")
async def get_consortium_stats(
    consortium_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))
):
    """Get statistics for a specific consortium"""
    
    consortium = await db.get(FLConsortium, consortium_id)
    if not consortium:
        raise HTTPException(status_code=404, detail="Consortium not found")
    
    # Count clients
    result = await db.execute(
        select(func.count(FLClient.id))
        .where(FLClient.consortium_id == consortium_id)
    )
    total_clients = result.scalar() or 0
    
    result = await db.execute(
        select(func.count(FLClient.id))
        .where(
            FLClient.consortium_id == consortium_id,
            FLClient.status == ClientStatus.ACTIVE
        )
    )
    active_clients = result.scalar() or 0
    
    # Count models
    result = await db.execute(
        select(func.count(FLModel.id))
        .where(FLModel.consortium_id == consortium_id)
    )
    total_models = result.scalar() or 0
    
    # Count rounds
    result = await db.execute(
        select(func.count(FLRound.id))
        .where(FLRound.consortium_id == consortium_id)
    )
    total_rounds = result.scalar() or 0
    
    # Total samples
    result = await db.execute(
        select(func.sum(FLRound.total_samples))
        .where(FLRound.consortium_id == consortium_id)
    )
    total_samples = result.scalar() or 0
    
    # Privacy budget
    result = await db.execute(
        select(func.sum(DPPrivacyLedger.epsilon_spent))
        .where(DPPrivacyLedger.consortium_id == consortium_id)
    )
    epsilon_spent = result.scalar() or 0.0
    
    return {
        "consortium_id": str(consortium_id),
        "consortium_name": consortium.name,
        "total_clients": total_clients,
        "active_clients": active_clients,
        "total_models": total_models,
        "total_rounds": total_rounds,
        "total_samples_processed": total_samples,
        "dp_epsilon_budget": consortium.dp_epsilon,
        "dp_epsilon_spent": epsilon_spent,
        "dp_epsilon_remaining": max(0, consortium.dp_epsilon - epsilon_spent)
    }


# Audit logs
@router.get("/audit-logs", response_model=List[AuditLogEntry])
async def get_audit_logs(
    event_type: Optional[str] = None,
    actor_id: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))
):
    """Query audit logs"""
    query = select(AuditLog).order_by(AuditLog.created_at.desc())
    
    if event_type:
        query = query.where(AuditLog.event_type == event_type)
    if actor_id:
        query = query.where(AuditLog.actor_id == actor_id)
    if resource_type:
        query = query.where(AuditLog.resource_type == resource_type)
    if resource_id:
        query = query.where(AuditLog.resource_id == resource_id)
    if start_date:
        query = query.where(AuditLog.created_at >= start_date)
    if end_date:
        query = query.where(AuditLog.created_at <= end_date)
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    logs = result.scalars().all()
    
    return [
        AuditLogEntry(
            id=log.id,
            event_type=log.event_type,
            event_action=log.event_action,
            actor_type=log.actor_type,
            actor_id=log.actor_id,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            details=log.details or {},
            created_at=log.created_at
        )
        for log in logs
    ]


# System health
@router.get("/system/health")
async def system_health(
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("*"))
):
    """Get system health status"""
    
    health = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {}
    }
    
    # Check database
    try:
        await db.execute(select(func.count(FLConsortium.id)))
        health["components"]["database"] = {"status": "healthy"}
    except Exception as e:
        health["status"] = "degraded"
        health["components"]["database"] = {"status": "unhealthy", "error": str(e)}
    
    # Add more health checks (Redis, Kafka, etc.) in production
    
    return health
