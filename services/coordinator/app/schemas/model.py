"""
Model and Model Version schemas.

Schemas for ML model management and versioning.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ModelStatus(str, Enum):
    """Model status options."""

    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"
    DEPRECATED = "deprecated"


class VersionStatus(str, Enum):
    """Model version status options."""

    UPLOADING = "uploading"
    AVAILABLE = "available"
    VALIDATED = "validated"
    DEPLOYED = "deployed"
    ARCHIVED = "archived"


class ModelArchitecture(BaseModel):
    """Model architecture specification."""

    type: str  # e.g., "cnn", "transformer", "mlp"
    layers: list[dict[str, Any]] | None = None
    input_shape: list[int] | None = None
    output_shape: list[int] | None = None
    num_parameters: int | None = None


class ModelHyperparameters(BaseModel):
    """Default hyperparameters for training."""

    learning_rate: float = 0.001
    batch_size: int = 32
    epochs_per_round: int = 1
    optimizer: str = "adam"
    loss_function: str = "cross_entropy"
    dp_epsilon: float | None = None
    dp_delta: float | None = None
    dp_max_grad_norm: float | None = None


class ModelBase(BaseModel):
    """Base model schema."""

    name: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(None, max_length=2000)
    framework: str = Field(default="pytorch", pattern="^(pytorch|tensorflow|jax)$")


class ModelCreate(ModelBase):
    """Schema for creating a new model."""

    consortium_id: UUID
    architecture: ModelArchitecture | None = None
    hyperparameters: ModelHyperparameters | None = None


class ModelUpdate(BaseModel):
    """Schema for updating a model."""

    name: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, max_length=2000)
    status: ModelStatus | None = None
    architecture: ModelArchitecture | None = None
    hyperparameters: ModelHyperparameters | None = None


class ModelResponse(ModelBase):
    """Model response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    consortium_id: UUID
    status: ModelStatus
    architecture: dict[str, Any] | None = None
    hyperparameters: dict[str, Any] | None = None
    current_version: int = 0
    created_at: datetime
    updated_at: datetime | None = None


class ModelDetailResponse(ModelResponse):
    """Detailed model response with versions."""

    versions: list["ModelVersionResponse"] = []
    total_rounds: int = 0
    latest_metrics: dict[str, Any] | None = None


class ModelVersionCreate(BaseModel):
    """Schema for creating a model version."""

    training_config: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None
    round_id: UUID | None = None


class ModelVersionResponse(BaseModel):
    """Model version response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    model_id: UUID
    version: int
    status: VersionStatus
    storage_path: str
    file_hash: str | None = None
    file_size_bytes: int | None = None
    metrics: dict[str, Any] | None = None
    training_config: dict[str, Any] | None = None
    round_id: UUID | None = None
    created_at: datetime


class ModelVersionUploadRequest(BaseModel):
    """Request for model version upload URL."""

    file_size_bytes: int
    file_hash: str = Field(..., min_length=64, max_length=64)  # SHA-256


class ModelVersionUploadResponse(BaseModel):
    """Response with upload URL."""

    version_id: UUID
    upload_url: str
    expires_at: datetime


class ModelDownloadResponse(BaseModel):
    """Response with download URL."""

    model_id: UUID
    version: int
    download_url: str
    file_hash: str | None = None
    file_size_bytes: int | None = None
    expires_at: datetime


class ModelMetrics(BaseModel):
    """Model performance metrics across rounds."""

    model_id: UUID
    total_rounds: int
    avg_accuracy: float | None = None
    avg_loss: float | None = None
    best_accuracy: float | None = None
    best_accuracy_round: int | None = None
    metrics_history: list[dict[str, Any]] = []
