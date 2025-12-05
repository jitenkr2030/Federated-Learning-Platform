"""
API endpoints for FL Rounds management
"""
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
import logging

from ..db.database import get_db
from ..db.models import FLRound, RoundStatus, FLClient, FLModel, RoundParticipation
from ..core.security import verify_token, require_permission
from ..core.config import settings

logger = logging.getLogger("coordinator.rounds")
router = APIRouter()


# Pydantic schemas
class RoundConfig(BaseModel):
    """Configuration for a training round"""
    num_local_epochs: int = Field(default=1, ge=1, le=100)
    batch_size: int = Field(default=32, ge=1, le=10000)
    learning_rate: float = Field(default=0.01, ge=0.0001, le=10.0)
    min_clients: int = Field(default=2, ge=1)
    max_clients: Optional[int] = None
    target_client_ids: Optional[List[str]] = None
    timeout_seconds: int = Field(default=3600, ge=60, le=86400)
    dp_noise_multiplier: Optional[float] = None


class StartRoundRequest(BaseModel):
    """Request to start a new FL round"""
    model_id: UUID
    consortium_id: UUID
    config: RoundConfig = RoundConfig()
    scheduled_at: Optional[datetime] = None


class RoundResponse(BaseModel):
    """Response for round operations"""
    id: UUID
    round_number: int
    model_id: UUID
    consortium_id: UUID
    status: str
    config: Dict[str, Any]
    participating_clients: int
    total_samples: int
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class RoundMetrics(BaseModel):
    """Metrics from a completed round"""
    round_id: UUID
    global_loss: Optional[float]
    global_accuracy: Optional[float]
    participating_clients: int
    total_samples: int
    aggregation_time_seconds: float
    metrics: Dict[str, Any]


@router.post("/", response_model=RoundResponse)
async def create_round(
    request: StartRoundRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:write"))
):
    """Create and schedule a new FL training round"""
    
    # Verify model exists
    model = await db.get(FLModel, request.model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Get next round number
    result = await db.execute(
        select(FLRound.round_number)
        .where(FLRound.model_id == request.model_id)
        .order_by(FLRound.round_number.desc())
        .limit(1)
    )
    last_round = result.scalar()
    next_round_number = (last_round or 0) + 1
    
    # Create round
    round = FLRound(
        round_number=next_round_number,
        model_id=request.model_id,
        consortium_id=request.consortium_id,
        status=RoundStatus.SCHEDULED if request.scheduled_at else RoundStatus.PENDING,
        config=request.config.model_dump(),
        min_clients=request.config.min_clients,
        max_clients=request.config.max_clients,
        num_local_epochs=request.config.num_local_epochs,
        batch_size=request.config.batch_size,
        learning_rate=request.config.learning_rate,
        dp_noise_multiplier=request.config.dp_noise_multiplier,
        scheduled_at=request.scheduled_at,
        timeout_seconds=request.config.timeout_seconds
    )
    
    db.add(round)
    await db.flush()
    
    # Select and invite clients
    background_tasks.add_task(
        select_and_invite_clients,
        round.id,
        request.config.target_client_ids
    )
    
    logger.info(f"Created round {round.id} (#{next_round_number}) for model {request.model_id}")
    
    return RoundResponse(
        id=round.id,
        round_number=round.round_number,
        model_id=round.model_id,
        consortium_id=round.consortium_id,
        status=round.status.value,
        config=round.config,
        participating_clients=0,
        total_samples=0,
        created_at=round.created_at,
        started_at=round.started_at,
        completed_at=round.completed_at
    )


@router.get("/", response_model=List[RoundResponse])
async def list_rounds(
    model_id: Optional[UUID] = None,
    consortium_id: Optional[UUID] = None,
    status: Optional[str] = None,
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:read"))
):
    """List FL rounds with optional filters"""
    query = select(FLRound).order_by(FLRound.created_at.desc())
    
    if model_id:
        query = query.where(FLRound.model_id == model_id)
    if consortium_id:
        query = query.where(FLRound.consortium_id == consortium_id)
    if status:
        query = query.where(FLRound.status == RoundStatus(status))
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    rounds = result.scalars().all()
    
    return [
        RoundResponse(
            id=r.id,
            round_number=r.round_number,
            model_id=r.model_id,
            consortium_id=r.consortium_id,
            status=r.status.value,
            config=r.config or {},
            participating_clients=r.participating_clients,
            total_samples=r.total_samples,
            created_at=r.created_at,
            started_at=r.started_at,
            completed_at=r.completed_at
        )
        for r in rounds
    ]


@router.get("/{round_id}", response_model=RoundResponse)
async def get_round(
    round_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:read"))
):
    """Get details of a specific round"""
    round = await db.get(FLRound, round_id)
    if not round:
        raise HTTPException(status_code=404, detail="Round not found")
    
    return RoundResponse(
        id=round.id,
        round_number=round.round_number,
        model_id=round.model_id,
        consortium_id=round.consortium_id,
        status=round.status.value,
        config=round.config or {},
        participating_clients=round.participating_clients,
        total_samples=round.total_samples,
        created_at=round.created_at,
        started_at=round.started_at,
        completed_at=round.completed_at
    )


@router.post("/{round_id}/start")
async def start_round(
    round_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:write"))
):
    """Start a pending round"""
    round = await db.get(FLRound, round_id)
    if not round:
        raise HTTPException(status_code=404, detail="Round not found")
    
    if round.status not in [RoundStatus.PENDING, RoundStatus.SCHEDULED]:
        raise HTTPException(
            status_code=400,
            detail=f"Round cannot be started from status {round.status.value}"
        )
    
    round.status = RoundStatus.IN_PROGRESS
    round.started_at = datetime.utcnow()
    
    # Trigger training notifications
    background_tasks.add_task(notify_clients_round_started, round_id)
    
    logger.info(f"Started round {round_id}")
    
    return {"status": "started", "round_id": str(round_id)}


@router.post("/{round_id}/cancel")
async def cancel_round(
    round_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:write"))
):
    """Cancel a round"""
    round = await db.get(FLRound, round_id)
    if not round:
        raise HTTPException(status_code=404, detail="Round not found")
    
    if round.status in [RoundStatus.COMPLETED, RoundStatus.CANCELLED]:
        raise HTTPException(
            status_code=400,
            detail=f"Round cannot be cancelled from status {round.status.value}"
        )
    
    round.status = RoundStatus.CANCELLED
    
    logger.info(f"Cancelled round {round_id}")
    
    return {"status": "cancelled", "round_id": str(round_id)}


@router.get("/{round_id}/metrics", response_model=RoundMetrics)
async def get_round_metrics(
    round_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:read"))
):
    """Get metrics from a completed round"""
    round = await db.get(FLRound, round_id)
    if not round:
        raise HTTPException(status_code=404, detail="Round not found")
    
    metrics = round.aggregated_metrics or {}
    
    return RoundMetrics(
        round_id=round.id,
        global_loss=metrics.get("loss"),
        global_accuracy=metrics.get("accuracy"),
        participating_clients=round.participating_clients,
        total_samples=round.total_samples,
        aggregation_time_seconds=metrics.get("aggregation_time", 0.0),
        metrics=metrics
    )


@router.get("/{round_id}/participations")
async def get_round_participations(
    round_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("rounds:read"))
):
    """Get client participations for a round"""
    result = await db.execute(
        select(RoundParticipation)
        .where(RoundParticipation.round_id == round_id)
    )
    participations = result.scalars().all()
    
    return [
        {
            "client_id": str(p.client_id),
            "status": p.status,
            "num_samples": p.num_samples,
            "training_time_seconds": p.training_time_seconds,
            "submitted_at": p.submitted_at.isoformat() if p.submitted_at else None
        }
        for p in participations
    ]


# Background tasks
async def select_and_invite_clients(round_id: UUID, target_client_ids: Optional[List[str]]):
    """Select and invite clients for a round"""
    # Implementation would:
    # 1. Query eligible clients based on criteria
    # 2. Create RoundParticipation records
    # 3. Send invitations via gRPC/message queue
    logger.info(f"Selecting clients for round {round_id}")
    pass


async def notify_clients_round_started(round_id: UUID):
    """Notify clients that round has started"""
    logger.info(f"Notifying clients for round {round_id}")
    pass
