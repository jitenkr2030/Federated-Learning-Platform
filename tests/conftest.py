"""
Pytest configuration and shared fixtures for FL Platform tests.

This module provides fixtures for database, API client, and mock services
used across all test modules.
"""

import asyncio
import os
from collections.abc import AsyncGenerator, Generator
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Set test environment
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing-only"


# =============================================================================
# Event Loop Fixture
# =============================================================================
@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# =============================================================================
# Database Fixtures
# =============================================================================
@pytest_asyncio.fixture(scope="function")
async def async_db_engine():
    """Create async database engine for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # Import models and create tables
    from services.coordinator.app.db.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def async_db_session(async_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create async database session for testing."""
    async_session = async_sessionmaker(
        async_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as session:
        yield session
        await session.rollback()


# =============================================================================
# Application Fixtures
# =============================================================================
@pytest.fixture(scope="function")
def app() -> FastAPI:
    """Create FastAPI application for testing."""
    from services.coordinator.app.main import app
    return app


@pytest.fixture(scope="function")
def client(app: FastAPI) -> Generator[TestClient, None, None]:
    """Create synchronous test client."""
    with TestClient(app) as client:
        yield client


@pytest_asyncio.fixture(scope="function")
async def async_client(app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """Create async test client."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


# =============================================================================
# Authentication Fixtures
# =============================================================================
@pytest.fixture
def mock_user() -> dict[str, Any]:
    """Create a mock user for testing."""
    return {
        "id": str(uuid4()),
        "email": "test@example.com",
        "full_name": "Test User",
        "role": "admin",
        "consortium_id": str(uuid4()),
        "is_active": True,
        "is_verified": True,
    }


@pytest.fixture
def auth_headers(mock_user: dict[str, Any]) -> dict[str, str]:
    """Create authentication headers for testing."""
    from services.coordinator.app.core.security import create_access_token

    token = create_access_token(
        data={
            "sub": mock_user["id"],
            "email": mock_user["email"],
            "role": mock_user["role"],
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers() -> dict[str, str]:
    """Create admin authentication headers."""
    from services.coordinator.app.core.security import create_access_token

    token = create_access_token(
        data={
            "sub": str(uuid4()),
            "email": "admin@example.com",
            "role": "admin",
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client_headers() -> dict[str, str]:
    """Create client (data_provider) authentication headers."""
    from services.coordinator.app.core.security import create_access_token

    token = create_access_token(
        data={
            "sub": str(uuid4()),
            "email": "client@example.com",
            "role": "data_provider",
        }
    )
    return {"Authorization": f"Bearer {token}"}


# =============================================================================
# Mock Fixtures
# =============================================================================
@pytest.fixture
def mock_redis() -> MagicMock:
    """Create mock Redis client."""
    redis_mock = MagicMock()
    redis_mock.get = AsyncMock(return_value=None)
    redis_mock.set = AsyncMock(return_value=True)
    redis_mock.delete = AsyncMock(return_value=True)
    redis_mock.expire = AsyncMock(return_value=True)
    return redis_mock


@pytest.fixture
def mock_aggregator() -> MagicMock:
    """Create mock aggregator service."""
    aggregator_mock = MagicMock()
    aggregator_mock.aggregate = AsyncMock(
        return_value={
            "status": "completed",
            "global_metrics": {"accuracy": 0.95, "loss": 0.05},
        }
    )
    return aggregator_mock


# =============================================================================
# Data Fixtures
# =============================================================================
@pytest.fixture
def sample_consortium() -> dict[str, Any]:
    """Create sample consortium data."""
    return {
        "name": "Test Consortium",
        "description": "A test consortium for unit testing",
        "industry": "healthcare",
        "config": {"dp_enabled": True, "min_clients": 2},
    }


@pytest.fixture
def sample_model() -> dict[str, Any]:
    """Create sample model data."""
    return {
        "name": "test-model",
        "description": "A test ML model",
        "framework": "pytorch",
        "architecture": {
            "type": "cnn",
            "layers": [
                {"type": "conv2d", "filters": 32},
                {"type": "dense", "units": 10},
            ],
        },
        "hyperparameters": {
            "learning_rate": 0.001,
            "batch_size": 32,
            "epochs_per_round": 1,
        },
    }


@pytest.fixture
def sample_client() -> dict[str, Any]:
    """Create sample client data."""
    return {
        "name": "test-client",
        "description": "A test FL client",
        "capabilities": {
            "cpu_cores": 4,
            "memory_gb": 16,
            "gpu_available": True,
            "framework": "pytorch",
            "dp_enabled": True,
        },
    }


@pytest.fixture
def sample_round_config() -> dict[str, Any]:
    """Create sample round configuration."""
    return {
        "epochs_per_round": 1,
        "batch_size": 32,
        "learning_rate": 0.001,
        "aggregation_method": "fedavg",
        "dp_enabled": True,
        "dp_epsilon": 1.0,
        "dp_delta": 1e-5,
    }


# =============================================================================
# Utility Fixtures
# =============================================================================
@pytest.fixture
def temp_model_file(tmp_path) -> str:
    """Create a temporary model file for testing."""
    import torch
    import torch.nn as nn

    class SimpleModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.fc = nn.Linear(10, 2)

        def forward(self, x):
            return self.fc(x)

    model = SimpleModel()
    model_path = tmp_path / "test_model.pt"
    torch.save(model.state_dict(), model_path)
    return str(model_path)


@pytest.fixture
def mock_flower_client() -> MagicMock:
    """Create mock Flower client."""
    client_mock = MagicMock()
    client_mock.get_parameters = MagicMock(return_value=[])
    client_mock.fit = MagicMock(
        return_value=([], 100, {"accuracy": 0.9})
    )
    client_mock.evaluate = MagicMock(
        return_value=(0.1, 100, {"accuracy": 0.9})
    )
    return client_mock
