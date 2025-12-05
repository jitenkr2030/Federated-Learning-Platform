"""
Secure Aggregator Service - Main Application
Handles secure aggregation of model updates using MPC or TEE
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime
import logging
import asyncio

from .config import settings
from .protocols.secure_agg import SecureAggregator
from .protocols.tee_aggregator import TEEAggregator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aggregator")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("Starting Secure Aggregator...")
    # Initialize aggregation protocols
    app.state.mpc_aggregator = SecureAggregator()
    app.state.tee_aggregator = TEEAggregator()
    yield
    logger.info("Shutting down Secure Aggregator...")


app = FastAPI(
    title="FL Secure Aggregator",
    description="Secure aggregation service for federated learning",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class ClientUpdate(BaseModel):
    """Encrypted model update from a client"""
    client_id: str
    round_id: UUID
    update_data: str  # Base64 encoded encrypted update
    num_samples: int
    attestation: Optional[str] = None
    signature: Optional[str] = None


class AggregationRequest(BaseModel):
    """Request to aggregate updates"""
    round_id: UUID
    model_id: UUID
    aggregation_type: str = "mpc"  # mpc or tee
    updates: List[ClientUpdate]
    config: Dict[str, Any] = {}


class AggregationResult(BaseModel):
    """Result of aggregation"""
    round_id: UUID
    model_id: UUID
    aggregated_update: str  # Base64 encoded
    total_samples: int
    participating_clients: int
    aggregation_time_seconds: float
    signature: str


class AttestationRequest(BaseModel):
    """Request for attestation verification"""
    client_id: str
    attestation_blob: str
    attestation_type: str  # sgx, nitro


# In-memory storage for pending updates (use Redis in production)
pending_updates: Dict[str, List[ClientUpdate]] = {}


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "fl-aggregator"}


@app.post("/v1/submit-update")
async def submit_update(update: ClientUpdate):
    """Submit an encrypted model update for aggregation"""
    round_key = str(update.round_id)
    
    # Verify attestation if provided
    if update.attestation:
        if not await verify_attestation(update.client_id, update.attestation):
            raise HTTPException(status_code=403, detail="Attestation verification failed")
    
    # Store update
    if round_key not in pending_updates:
        pending_updates[round_key] = []
    
    pending_updates[round_key].append(update)
    
    logger.info(
        f"Received update from client {update.client_id} for round {update.round_id}"
    )
    
    return {
        "status": "accepted",
        "round_id": str(update.round_id),
        "client_id": update.client_id,
        "updates_received": len(pending_updates[round_key])
    }


@app.post("/v1/aggregate", response_model=AggregationResult)
async def aggregate(
    request: AggregationRequest,
    background_tasks: BackgroundTasks
):
    """Perform secure aggregation on collected updates"""
    start_time = datetime.utcnow()
    
    if len(request.updates) < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 client updates required for secure aggregation"
        )
    
    # Select aggregation protocol
    if request.aggregation_type == "tee":
        aggregator = app.state.tee_aggregator
    else:
        aggregator = app.state.mpc_aggregator
    
    try:
        # Perform aggregation
        result = await aggregator.aggregate(
            updates=[u.update_data for u in request.updates],
            weights=[u.num_samples for u in request.updates],
            config=request.config
        )
        
        # Calculate total samples
        total_samples = sum(u.num_samples for u in request.updates)
        
        # Sign the result
        signature = await aggregator.sign_result(result)
        
        elapsed = (datetime.utcnow() - start_time).total_seconds()
        
        logger.info(
            f"Aggregated {len(request.updates)} updates for round {request.round_id} "
            f"in {elapsed:.2f}s"
        )
        
        # Clean up pending updates
        round_key = str(request.round_id)
        if round_key in pending_updates:
            del pending_updates[round_key]
        
        # Notify coordinator asynchronously
        background_tasks.add_task(
            notify_aggregation_complete,
            request.round_id,
            request.model_id
        )
        
        return AggregationResult(
            round_id=request.round_id,
            model_id=request.model_id,
            aggregated_update=result,
            total_samples=total_samples,
            participating_clients=len(request.updates),
            aggregation_time_seconds=elapsed,
            signature=signature
        )
        
    except Exception as e:
        logger.error(f"Aggregation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Aggregation failed: {str(e)}")


@app.get("/v1/round/{round_id}/status")
async def get_round_status(round_id: UUID):
    """Get status of a pending aggregation round"""
    round_key = str(round_id)
    
    if round_key not in pending_updates:
        return {
            "round_id": str(round_id),
            "status": "not_found",
            "updates_received": 0
        }
    
    updates = pending_updates[round_key]
    
    return {
        "round_id": str(round_id),
        "status": "collecting",
        "updates_received": len(updates),
        "client_ids": [u.client_id for u in updates]
    }


@app.post("/v1/verify-attestation")
async def verify_attestation_endpoint(request: AttestationRequest):
    """Verify client attestation"""
    is_valid = await verify_attestation(
        request.client_id,
        request.attestation_blob,
        request.attestation_type
    )
    
    return {
        "client_id": request.client_id,
        "attestation_type": request.attestation_type,
        "valid": is_valid
    }


@app.get("/v1/attestation/report")
async def get_attestation_report():
    """Get attestation report for this aggregator (for TEE mode)"""
    if hasattr(app.state, 'tee_aggregator'):
        report = await app.state.tee_aggregator.get_attestation_report()
        return {"attestation_report": report}
    return {"attestation_report": None, "mode": "mpc"}


# Helper functions
async def verify_attestation(
    client_id: str,
    attestation_blob: str,
    attestation_type: str = "sgx"
) -> bool:
    """Verify remote attestation from a client"""
    # In production, implement actual attestation verification:
    # - For SGX: verify quote with Intel Attestation Service
    # - For Nitro: verify with AWS Nitro attestation service
    logger.info(f"Verifying {attestation_type} attestation for client {client_id}")
    return True


async def notify_aggregation_complete(round_id: UUID, model_id: UUID):
    """Notify coordinator that aggregation is complete"""
    # In production, send to message queue or call coordinator API
    logger.info(f"Notifying coordinator: round {round_id} aggregation complete")
