"""
Pydantic schemas for API request/response validation.

This module exports all schema classes used throughout the API endpoints.
"""

from .auth import (
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    TokenPayload,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from .client import (
    ClientCreate,
    ClientHeartbeat,
    ClientRegistrationResponse,
    ClientResponse,
    ClientUpdate,
)
from .common import (
    ErrorResponse,
    HealthCheckResponse,
    PaginatedResponse,
    SuccessResponse,
)
from .consortium import (
    ConsortiumCreate,
    ConsortiumResponse,
    ConsortiumUpdate,
)
from .model import (
    ModelCreate,
    ModelResponse,
    ModelUpdate,
    ModelVersionCreate,
    ModelVersionResponse,
)
from .round import (
    ClientParticipationResponse,
    RoundCreate,
    RoundResponse,
    RoundUpdate,
    UpdateSubmission,
)

__all__ = [
    # Auth
    "LoginRequest",
    "LoginResponse",
    "RefreshTokenRequest",
    "TokenPayload",
    "UserCreate",
    "UserResponse",
    "UserUpdate",
    # Client
    "ClientCreate",
    "ClientHeartbeat",
    "ClientRegistrationResponse",
    "ClientResponse",
    "ClientUpdate",
    # Common
    "ErrorResponse",
    "HealthCheckResponse",
    "PaginatedResponse",
    "SuccessResponse",
    # Consortium
    "ConsortiumCreate",
    "ConsortiumResponse",
    "ConsortiumUpdate",
    # Model
    "ModelCreate",
    "ModelResponse",
    "ModelUpdate",
    "ModelVersionCreate",
    "ModelVersionResponse",
    # Round
    "ClientParticipationResponse",
    "RoundCreate",
    "RoundResponse",
    "RoundUpdate",
    "UpdateSubmission",
]
