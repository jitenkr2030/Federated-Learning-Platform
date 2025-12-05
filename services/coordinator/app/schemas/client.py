"""
Client schemas.

Schemas for FL client registration and management.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ClientStatus(str, Enum):
    """Client status options."""

    REGISTERED = "registered"
    ACTIVE = "active"
    TRAINING = "training"
    INACTIVE = "inactive"
    REVOKED = "revoked"


class ClientCapabilities(BaseModel):
    """Client hardware and software capabilities."""

    cpu_cores: int | None = None
    memory_gb: float | None = None
    gpu_available: bool = False
    gpu_memory_gb: float | None = None
    gpu_model: str | None = None
    framework: str = "pytorch"
    framework_version: str | None = None
    max_batch_size: int | None = None
    dp_enabled: bool = True
    tee_enabled: bool = False
    tee_type: str | None = None  # sgx, nitro


class ClientBase(BaseModel):
    """Base client schema."""

    name: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)


class ClientCreate(ClientBase):
    """Schema for registering a new client."""

    consortium_id: UUID
    capabilities: ClientCapabilities | None = None
    public_key: str | None = Field(None, description="Client's public key for secure communication")

    @field_validator("public_key")
    @classmethod
    def validate_public_key(cls, v: str | None) -> str | None:
        """Validate public key format."""
        if v is not None:
            if not v.startswith("-----BEGIN PUBLIC KEY-----"):
                raise ValueError("Invalid public key format")
        return v


class ClientUpdate(BaseModel):
    """Schema for updating a client."""

    name: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, max_length=1000)
    status: ClientStatus | None = None
    capabilities: ClientCapabilities | None = None
    public_key: str | None = None


class ClientResponse(ClientBase):
    """Client response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: str
    consortium_id: UUID
    status: ClientStatus
    capabilities: dict[str, Any] | None = None
    ip_address: str | None = None
    last_heartbeat: datetime | None = None
    data_samples_count: int = 0
    created_at: datetime
    updated_at: datetime | None = None


class ClientRegistrationResponse(BaseModel):
    """Response after client registration."""

    client_id: str
    client_secret: str  # Only returned once during registration
    coordinator_url: str
    aggregator_url: str
    message: str = "Client registered successfully. Store your client_secret securely."


class ClientHeartbeat(BaseModel):
    """Client heartbeat/status update."""

    status: ClientStatus
    data_samples_count: int | None = None
    capabilities: ClientCapabilities | None = None
    current_round_id: UUID | None = None
    metrics: dict[str, Any] | None = Field(
        None,
        description="Current system metrics (CPU, memory, GPU usage)",
    )


class ClientHeartbeatResponse(BaseModel):
    """Response to client heartbeat."""

    acknowledged: bool = True
    server_time: datetime = Field(default_factory=datetime.utcnow)
    pending_round: UUID | None = None
    message: str | None = None


class ClientMetrics(BaseModel):
    """Client performance metrics."""

    client_id: UUID
    rounds_participated: int = 0
    rounds_completed: int = 0
    rounds_failed: int = 0
    total_training_time_seconds: float = 0
    avg_training_time_seconds: float | None = None
    total_samples_processed: int = 0
    last_participation: datetime | None = None
