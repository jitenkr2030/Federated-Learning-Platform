"""
API endpoints for FL Client management
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
import secrets
import logging

from ..db.database import get_db
from ..db.models import FLClient, ClientStatus, FLConsortium
from ..core.security import (
    verify_token, require_permission, generate_client_secret,
    hash_password, hash_client_id
)
from ..core.config import settings

logger = logging.getLogger("coordinator.clients")
router = APIRouter()


class ClientRegistration(BaseModel):
    """Request to register a new FL client"""
    name: str = Field(..., min_length=1, max_length=255)
    organization: str = Field(..., min_length=1, max_length=255)
    consortium_id: UUID
    capabilities: Optional[Dict[str, Any]] = {}
    hardware_info: Optional[Dict[str, Any]] = {}
    public_key: Optional[str] = None
    attestation_type: Optional[str] = None


class ClientResponse(BaseModel):
    """Response for client operations"""
    id: UUID
    client_id: str
    name: str
    organization: str
    consortium_id: UUID
    status: str
    capabilities: Dict[str, Any]
    total_rounds_participated: int
    total_samples_contributed: int
    last_seen_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class ClientCredentials(BaseModel):
    """Credentials returned on registration"""
    client_id: str
    api_key: str
    message: str


class ClientHeartbeat(BaseModel):
    """Heartbeat request from client"""
    status: str
    hardware_metrics: Optional[Dict[str, Any]] = {}


class ClientUpdate(BaseModel):
    """Update model for client"""
    update_hash: str
    update_data: bytes  # Encrypted model update
    num_samples: int
    local_metrics: Dict[str, Any] = {}
    training_time_seconds: float


@router.post("/register", response_model=ClientCredentials)
async def register_client(
    registration: ClientRegistration,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:write"))
):
    """Register a new FL client"""
    
    # Verify consortium exists
    consortium = await db.get(FLConsortium, registration.consortium_id)
    if not consortium:
        raise HTTPException(status_code=404, detail="Consortium not found")
    
    # Generate client credentials
    raw_client_id = f"{registration.organization}_{secrets.token_hex(8)}"
    client_id = hash_client_id(raw_client_id)
    api_key = generate_client_secret()
    
    # Create client
    client = FLClient(
        client_id=client_id,
        name=registration.name,
        organization=registration.organization,
        consortium_id=registration.consortium_id,
        status=ClientStatus.REGISTERED,
        api_key_hash=hash_password(api_key),
        public_key=registration.public_key,
        capabilities=registration.capabilities or {},
        hardware_info=registration.hardware_info or {},
        attestation_type=registration.attestation_type
    )
    
    db.add(client)
    await db.flush()
    
    logger.info(f"Registered client {client.id} for organization {registration.organization}")
    
    return ClientCredentials(
        client_id=client_id,
        api_key=api_key,
        message="Store your API key securely. It cannot be retrieved later."
    )


@router.get("/", response_model=List[ClientResponse])
async def list_clients(
    consortium_id: Optional[UUID] = None,
    status: Optional[str] = None,
    organization: Optional[str] = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:read"))
):
    """List FL clients with optional filters"""
    query = select(FLClient).order_by(FLClient.created_at.desc())
    
    if consortium_id:
        query = query.where(FLClient.consortium_id == consortium_id)
    if status:
        query = query.where(FLClient.status == ClientStatus(status))
    if organization:
        query = query.where(FLClient.organization.ilike(f"%{organization}%"))
    
    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    clients = result.scalars().all()
    
    return [
        ClientResponse(
            id=c.id,
            client_id=c.client_id,
            name=c.name,
            organization=c.organization,
            consortium_id=c.consortium_id,
            status=c.status.value,
            capabilities=c.capabilities or {},
            total_rounds_participated=c.total_rounds_participated,
            total_samples_contributed=c.total_samples_contributed,
            last_seen_at=c.last_seen_at,
            created_at=c.created_at
        )
        for c in clients
    ]


@router.get("/{client_id}", response_model=ClientResponse)
async def get_client(
    client_id: str,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:read"))
):
    """Get details of a specific client"""
    result = await db.execute(
        select(FLClient).where(FLClient.client_id == client_id)
    )
    client = result.scalar_one_or_none()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    return ClientResponse(
        id=client.id,
        client_id=client.client_id,
        name=client.name,
        organization=client.organization,
        consortium_id=client.consortium_id,
        status=client.status.value,
        capabilities=client.capabilities or {},
        total_rounds_participated=client.total_rounds_participated,
        total_samples_contributed=client.total_samples_contributed,
        last_seen_at=client.last_seen_at,
        created_at=client.created_at
    )


@router.post("/{client_id}/heartbeat")
async def client_heartbeat(
    client_id: str,
    heartbeat: ClientHeartbeat,
    db: AsyncSession = Depends(get_db)
):
    """Receive heartbeat from client"""
    result = await db.execute(
        select(FLClient).where(FLClient.client_id == client_id)
    )
    client = result.scalar_one_or_none()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    # Update client status
    client.last_seen_at = datetime.utcnow()
    if heartbeat.status == "active" and client.status == ClientStatus.REGISTERED:
        client.status = ClientStatus.ACTIVE
    
    if heartbeat.hardware_metrics:
        client.hardware_info = {
            **(client.hardware_info or {}),
            "latest_metrics": heartbeat.hardware_metrics
        }
    
    return {"status": "ok", "next_heartbeat_seconds": 60}


@router.post("/{client_id}/activate")
async def activate_client(
    client_id: str,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:write"))
):
    """Activate a registered client"""
    result = await db.execute(
        select(FLClient).where(FLClient.client_id == client_id)
    )
    client = result.scalar_one_or_none()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    if client.status == ClientStatus.REVOKED:
        raise HTTPException(status_code=400, detail="Cannot activate revoked client")
    
    client.status = ClientStatus.ACTIVE
    
    logger.info(f"Activated client {client_id}")
    
    return {"status": "activated", "client_id": client_id}


@router.post("/{client_id}/revoke")
async def revoke_client(
    client_id: str,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:write"))
):
    """Revoke a client's access"""
    result = await db.execute(
        select(FLClient).where(FLClient.client_id == client_id)
    )
    client = result.scalar_one_or_none()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    client.status = ClientStatus.REVOKED
    
    logger.warning(f"Revoked client {client_id}")
    
    return {"status": "revoked", "client_id": client_id}


@router.post("/{client_id}/rotate-key")
async def rotate_api_key(
    client_id: str,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:write"))
):
    """Rotate a client's API key"""
    result = await db.execute(
        select(FLClient).where(FLClient.client_id == client_id)
    )
    client = result.scalar_one_or_none()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    # Generate new API key
    new_api_key = generate_client_secret()
    client.api_key_hash = hash_password(new_api_key)
    
    logger.info(f"Rotated API key for client {client_id}")
    
    return {
        "client_id": client_id,
        "new_api_key": new_api_key,
        "message": "Store your new API key securely. The old key is now invalid."
    }


@router.get("/{client_id}/stats")
async def get_client_stats(
    client_id: str,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_permission("clients:read"))
):
    """Get statistics for a client"""
    result = await db.execute(
        select(FLClient).where(FLClient.client_id == client_id)
    )
    client = result.scalar_one_or_none()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    return {
        "client_id": client_id,
        "total_rounds_participated": client.total_rounds_participated,
        "total_samples_contributed": client.total_samples_contributed,
        "status": client.status.value,
        "last_seen_at": client.last_seen_at.isoformat() if client.last_seen_at else None,
        "member_since": client.created_at.isoformat()
    }
