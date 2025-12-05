"""
API endpoints for FL Model management
"""
from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
import hashlib
import logging

from ..db.database import get_db
from ..db.models import FLModel, ModelStatus, FLConsortium
from ..core.security import verify_token, require_permission
from ..core.config import settings

logger = logging.getLogger("coordinator.models")
router = APIRouter()


class ModelCreate(BaseModel):
    """Request to create a new model"""
    name: str = Field(..., min_length=1, max_length=255)
    version: str = Field(..., min_length=1, max_length=50)
    consortium_id: UUID
    framework: str = Field(..., pattern="^(pytorch|tensorflow|onnx)$")
    architecture: Dict[str, Any] = {}
    hyperparameters: Dict[str, Any] = {}


class ModelResponse(BaseModel):
    """Response for model operations"""
    id: UUID
    name: str
    version: str
    consortium_id: UUID
    status: str
    framework: str
    architecture: Dict[str, Any]
    hyperparameters: Dict[str, Any]
    metrics: Dict[str, Any]
    dp_epsilon_spent: float
    total_rounds: int
    artifact_hash: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ModelMetrics(BaseModel):
    """Model performance metrics"""
    model_id: UUID
    version: str
    loss: float
    accuracy: float
    precision: Optional[float]
    recall: Optional[float]
    f1_score: Optional[float]
    custom_metrics: Dict[str, Any] = {}


class ModelValidation(BaseModel):
    """Model validation results"""
    model_id: UUID
    validation_type: str
    passed: bool
    scores: Dict[str, float]
    fairness_metrics: Optional[Dict[str, float]]
    notes: Optional[str]


@router.post("/", response_model=ModelResponse)
async def create_model(
    request: ModelCreate,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:write"))
):
    """Create a new FL model"""
    
    # Verify consortium exists
    consortium = await db.get(FLConsortium, request.consortium_id)
    if not consortium:
        raise HTTPException(status_code=404, detail="Consortium not found")
    
    # Check for duplicate version
    result = await db.execute(
        select(FLModel).where(
            FLModel.consortium_id == request.consortium_id,
            FLModel.name == request.name,
            FLModel.version == request.version
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail=f"Model {request.name} version {request.version} already exists"
        )
    
    model = FLModel(
        name=request.name,
        version=request.version,
        consortium_id=request.consortium_id,
        framework=request.framework,
        architecture=request.architecture,
        hyperparameters=request.hyperparameters,
        status=ModelStatus.DRAFT
    )
    
    db.add(model)
    await db.flush()
    
    logger.info(f"Created model {model.id}: {request.name} v{request.version}")
    
    return ModelResponse(
        id=model.id,
        name=model.name,
        version=model.version,
        consortium_id=model.consortium_id,
        status=model.status.value,
        framework=model.framework,
        architecture=model.architecture or {},
        hyperparameters=model.hyperparameters or {},
        metrics=model.metrics or {},
        dp_epsilon_spent=model.dp_epsilon_spent,
        total_rounds=model.total_rounds,
        artifact_hash=model.artifact_hash,
        created_at=model.created_at,
        updated_at=model.updated_at
    )


@router.get("/", response_model=List[ModelResponse])
async def list_models(
    consortium_id: Optional[UUID] = None,
    status: Optional[str] = None,
    framework: Optional[str] = None,
    limit: int = Query(default=50, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:read"))
):
    """List FL models with optional filters"""
    query = select(FLModel).order_by(FLModel.created_at.desc())
    
    if consortium_id:
        query = query.where(FLModel.consortium_id == consortium_id)
    if status:
        query = query.where(FLModel.status == ModelStatus(status))
    if framework:
        query = query.where(FLModel.framework == framework)
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    models = result.scalars().all()
    
    return [
        ModelResponse(
            id=m.id,
            name=m.name,
            version=m.version,
            consortium_id=m.consortium_id,
            status=m.status.value,
            framework=m.framework,
            architecture=m.architecture or {},
            hyperparameters=m.hyperparameters or {},
            metrics=m.metrics or {},
            dp_epsilon_spent=m.dp_epsilon_spent,
            total_rounds=m.total_rounds,
            artifact_hash=m.artifact_hash,
            created_at=m.created_at,
            updated_at=m.updated_at
        )
        for m in models
    ]


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:read"))
):
    """Get details of a specific model"""
    model = await db.get(FLModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    return ModelResponse(
        id=model.id,
        name=model.name,
        version=model.version,
        consortium_id=model.consortium_id,
        status=model.status.value,
        framework=model.framework,
        architecture=model.architecture or {},
        hyperparameters=model.hyperparameters or {},
        metrics=model.metrics or {},
        dp_epsilon_spent=model.dp_epsilon_spent,
        total_rounds=model.total_rounds,
        artifact_hash=model.artifact_hash,
        created_at=model.created_at,
        updated_at=model.updated_at
    )


@router.post("/{model_id}/upload-artifact")
async def upload_model_artifact(
    model_id: UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:write"))
):
    """Upload model artifact (weights/checkpoint)"""
    model = await db.get(FLModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Read and hash the file
    content = await file.read()
    artifact_hash = hashlib.sha256(content).hexdigest()
    
    # In production, upload to object storage (S3, GCS, etc.)
    artifact_path = f"models/{model_id}/{artifact_hash}"
    
    model.artifact_path = artifact_path
    model.artifact_hash = artifact_hash
    
    logger.info(f"Uploaded artifact for model {model_id}: {artifact_hash}")
    
    return {
        "model_id": str(model_id),
        "artifact_path": artifact_path,
        "artifact_hash": artifact_hash,
        "size_bytes": len(content)
    }


@router.post("/{model_id}/approve")
async def approve_model(
    model_id: UUID,
    validation: ModelValidation,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:write"))
):
    """Approve a model after validation"""
    model = await db.get(FLModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if not validation.passed:
        raise HTTPException(
            status_code=400,
            detail="Cannot approve model that failed validation"
        )
    
    model.status = ModelStatus.APPROVED
    model.validation_results = {
        "validation_type": validation.validation_type,
        "passed": validation.passed,
        "scores": validation.scores,
        "fairness_metrics": validation.fairness_metrics,
        "approved_at": datetime.utcnow().isoformat(),
        "approved_by": token_data.get("sub")
    }
    
    logger.info(f"Approved model {model_id}")
    
    return {"status": "approved", "model_id": str(model_id)}


@router.post("/{model_id}/deploy")
async def deploy_model(
    model_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:write"))
):
    """Deploy an approved model"""
    model = await db.get(FLModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if model.status != ModelStatus.APPROVED:
        raise HTTPException(
            status_code=400,
            detail="Only approved models can be deployed"
        )
    
    model.status = ModelStatus.DEPLOYED
    
    logger.info(f"Deployed model {model_id}")
    
    return {"status": "deployed", "model_id": str(model_id)}


@router.post("/{model_id}/rollback")
async def rollback_model(
    model_id: UUID,
    reason: str = Query(..., min_length=10),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:write"))
):
    """Rollback a deployed model"""
    model = await db.get(FLModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    if model.status != ModelStatus.DEPLOYED:
        raise HTTPException(
            status_code=400,
            detail="Only deployed models can be rolled back"
        )
    
    model.status = ModelStatus.ROLLED_BACK
    model.metrics = {
        **(model.metrics or {}),
        "rollback_reason": reason,
        "rolled_back_at": datetime.utcnow().isoformat(),
        "rolled_back_by": token_data.get("sub")
    }
    
    logger.warning(f"Rolled back model {model_id}: {reason}")
    
    return {"status": "rolled_back", "model_id": str(model_id)}


@router.get("/{model_id}/privacy-budget")
async def get_privacy_budget(
    model_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("models:read"))
):
    """Get privacy budget (DP epsilon) consumption for a model"""
    model = await db.get(FLModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Get consortium settings for max budget
    consortium = await db.get(FLConsortium, model.consortium_id)
    max_epsilon = consortium.dp_epsilon if consortium else 10.0
    
    return {
        "model_id": str(model_id),
        "epsilon_spent": model.dp_epsilon_spent,
        "epsilon_budget": max_epsilon,
        "epsilon_remaining": max(0, max_epsilon - model.dp_epsilon_spent),
        "total_rounds": model.total_rounds,
        "avg_epsilon_per_round": (
            model.dp_epsilon_spent / model.total_rounds
            if model.total_rounds > 0 else 0
        )
    }
