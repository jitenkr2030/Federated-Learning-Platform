"""
Consortium schemas.

Schemas for consortium/organization management.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConsortiumStatus(str, Enum):
    """Consortium status options."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class ConsortiumBase(BaseModel):
    """Base consortium schema."""

    name: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(None, max_length=2000)
    industry: str | None = Field(None, max_length=100)


class ConsortiumCreate(ConsortiumBase):
    """Schema for creating a consortium."""

    config: dict[str, Any] | None = Field(
        default=None,
        description="Consortium-specific configuration (DP settings, aggregation method, etc.)",
    )


class ConsortiumUpdate(BaseModel):
    """Schema for updating a consortium."""

    name: str | None = Field(None, min_length=2, max_length=255)
    description: str | None = Field(None, max_length=2000)
    industry: str | None = Field(None, max_length=100)
    status: ConsortiumStatus | None = None
    config: dict[str, Any] | None = None


class ConsortiumResponse(ConsortiumBase):
    """Consortium response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: ConsortiumStatus
    config: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime | None = None


class ConsortiumDetailResponse(ConsortiumResponse):
    """Detailed consortium response with statistics."""

    total_clients: int = 0
    active_clients: int = 0
    total_models: int = 0
    total_rounds_completed: int = 0
    total_users: int = 0


class ConsortiumStats(BaseModel):
    """Consortium statistics."""

    consortium_id: UUID
    total_clients: int
    active_clients: int
    total_models: int
    active_models: int
    total_rounds: int
    completed_rounds: int
    failed_rounds: int
    total_data_samples: int
    avg_round_duration_seconds: float | None = None
    last_activity: datetime | None = None
