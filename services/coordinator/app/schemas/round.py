"""
Round and Training schemas.

Schemas for federated learning round management.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RoundStatus(str, Enum):
    """Round status options."""

    PENDING = "pending"
    CLIENT_SELECTION = "client_selection"
    TRAINING = "training"
    AGGREGATING = "aggregating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ParticipationStatus(str, Enum):
    """Client participation status in a round."""

    SELECTED = "selected"
    ACKNOWLEDGED = "acknowledged"
    TRAINING = "training"
    SUBMITTED = "submitted"
    AGGREGATED = "aggregated"
    FAILED = "failed"
    TIMEOUT = "timeout"


class AggregationMethod(str, Enum):
    """Aggregation methods."""

    FEDAVG = "fedavg"
    FEDPROX = "fedprox"
    FEDADAM = "fedadam"
    SCAFFOLD = "scaffold"
    SECURE_AGG = "secure_agg"
    TEE_AGG = "tee_agg"


class RoundConfig(BaseModel):
    """Round training configuration."""

    epochs_per_round: int = Field(default=1, ge=1, le=100)
    batch_size: int = Field(default=32, ge=1, le=1024)
    learning_rate: float = Field(default=0.001, gt=0)
    aggregation_method: AggregationMethod = AggregationMethod.FEDAVG
    dp_enabled: bool = True
    dp_epsilon: float | None = Field(default=1.0, ge=0.1)
    dp_delta: float | None = Field(default=1e-5, gt=0, lt=1)
    dp_max_grad_norm: float | None = Field(default=1.0, gt=0)
    client_selection_strategy: str = "random"  # random, weighted, contribution_based
    custom_config: dict[str, Any] | None = None


class RoundBase(BaseModel):
    """Base round schema."""

    min_clients: int = Field(default=2, ge=1, le=1000)
    max_clients: int | None = Field(default=None, ge=1, le=1000)
    timeout_seconds: int = Field(default=3600, ge=60, le=86400)


class RoundCreate(RoundBase):
    """Schema for creating a new round."""

    model_id: UUID
    config: RoundConfig | None = None


class RoundUpdate(BaseModel):
    """Schema for updating a round."""

    status: RoundStatus | None = None
    config: RoundConfig | None = None
    error_message: str | None = None


class RoundResponse(RoundBase):
    """Round response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    round_number: int
    model_id: UUID
    status: RoundStatus
    config: dict[str, Any] | None = None
    aggregation_method: str = "fedavg"
    started_at: datetime | None = None
    completed_at: datetime | None = None
    global_metrics: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime


class RoundDetailResponse(RoundResponse):
    """Detailed round response with participants."""

    participants: list["ClientParticipationResponse"] = []
    total_participants: int = 0
    completed_participants: int = 0
    failed_participants: int = 0


class ClientParticipationResponse(BaseModel):
    """Client participation in a round."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    round_id: UUID
    status: ParticipationStatus
    samples_used: int | None = None
    training_time_seconds: float | None = None
    local_metrics: dict[str, Any] | None = None
    submitted_at: datetime | None = None
    created_at: datetime


class UpdateSubmission(BaseModel):
    """Model update submission from client."""

    round_id: UUID
    samples_used: int = Field(..., ge=1)
    training_time_seconds: float = Field(..., ge=0)
    local_metrics: dict[str, Any] | None = None
    update_hash: str = Field(..., min_length=64, max_length=64)  # SHA-256 hash
    encrypted_update: str | None = Field(None, description="Base64 encoded encrypted model update")


class UpdateSubmissionResponse(BaseModel):
    """Response after update submission."""

    participation_id: UUID
    status: ParticipationStatus
    message: str = "Update submitted successfully"
    aggregation_status: str | None = None


class RoundStartRequest(BaseModel):
    """Request to start a round."""

    client_ids: list[UUID] | None = Field(
        None,
        description="Specific clients to include. If None, uses selection strategy.",
    )
    force_start: bool = Field(
        default=False,
        description="Start even if minimum clients not met",
    )


class RoundStartResponse(BaseModel):
    """Response after starting a round."""

    round_id: UUID
    round_number: int
    status: RoundStatus
    selected_clients: list[UUID]
    model_version: int
    config: dict[str, Any]
    message: str


class AggregationResult(BaseModel):
    """Aggregation result schema."""

    round_id: UUID
    status: str
    global_metrics: dict[str, Any] | None = None
    new_model_version: int | None = None
    participants_aggregated: int
    total_samples: int
    aggregation_time_seconds: float
    error_message: str | None = None


class RoundMetrics(BaseModel):
    """Round performance metrics."""

    round_id: UUID
    round_number: int
    total_participants: int
    successful_participants: int
    failed_participants: int
    total_samples: int
    avg_training_time_seconds: float | None = None
    total_round_time_seconds: float | None = None
    global_accuracy: float | None = None
    global_loss: float | None = None
    per_client_metrics: list[dict[str, Any]] = []
