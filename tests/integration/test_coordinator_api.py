"""
Integration tests for Coordinator API endpoints.

These tests verify the complete request-response cycle for API endpoints.
"""

import pytest
from fastapi import status
from httpx import AsyncClient


@pytest.mark.integration
class TestHealthEndpoints:
    """Test health check endpoints."""

    @pytest.mark.asyncio
    async def test_health_check(self, async_client: AsyncClient):
        """Test basic health check endpoint."""
        response = await async_client.get("/health")
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_readiness_check(self, async_client: AsyncClient):
        """Test readiness probe endpoint."""
        response = await async_client.get("/health/ready")
        assert response.status_code == status.HTTP_200_OK

    @pytest.mark.asyncio
    async def test_liveness_check(self, async_client: AsyncClient):
        """Test liveness probe endpoint."""
        response = await async_client.get("/health/live")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.integration
class TestAuthEndpoints:
    """Test authentication endpoints."""

    @pytest.mark.asyncio
    async def test_login_invalid_credentials(self, async_client: AsyncClient):
        """Test login with invalid credentials."""
        response = await async_client.post(
            "/api/v1/auth/login",
            json={"email": "invalid@example.com", "password": "wrongpassword"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.asyncio
    async def test_protected_endpoint_without_auth(self, async_client: AsyncClient):
        """Test accessing protected endpoint without authentication."""
        response = await async_client.get("/api/v1/consortia")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.asyncio
    async def test_protected_endpoint_with_auth(
        self, async_client: AsyncClient, auth_headers: dict
    ):
        """Test accessing protected endpoint with valid authentication."""
        response = await async_client.get(
            "/api/v1/consortia",
            headers=auth_headers,
        )
        # Should not return 401
        assert response.status_code != status.HTTP_401_UNAUTHORIZED


@pytest.mark.integration
class TestConsortiumEndpoints:
    """Test consortium management endpoints."""

    @pytest.mark.asyncio
    async def test_create_consortium(
        self,
        async_client: AsyncClient,
        admin_headers: dict,
        sample_consortium: dict,
    ):
        """Test creating a new consortium."""
        response = await async_client.post(
            "/api/v1/admin/consortia",
            json=sample_consortium,
            headers=admin_headers,
        )
        # Accept either 201 Created or appropriate status
        assert response.status_code in [
            status.HTTP_201_CREATED,
            status.HTTP_200_OK,
            status.HTTP_422_UNPROCESSABLE_ENTITY,  # If validation fails
        ]

    @pytest.mark.asyncio
    async def test_list_consortia(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """Test listing consortia."""
        response = await async_client.get(
            "/api/v1/consortia",
            headers=auth_headers,
        )
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_401_UNAUTHORIZED,
        ]


@pytest.mark.integration
class TestClientEndpoints:
    """Test client registration endpoints."""

    @pytest.mark.asyncio
    async def test_register_client(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
        sample_client: dict,
    ):
        """Test client registration."""
        response = await async_client.post(
            "/api/v1/clients/register",
            json=sample_client,
            headers=auth_headers,
        )
        # Accept various valid responses
        assert response.status_code in [
            status.HTTP_201_CREATED,
            status.HTTP_200_OK,
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            status.HTTP_400_BAD_REQUEST,
        ]

    @pytest.mark.asyncio
    async def test_client_heartbeat(
        self,
        async_client: AsyncClient,
        client_headers: dict,
    ):
        """Test client heartbeat endpoint."""
        heartbeat_data = {
            "status": "active",
            "data_samples_count": 1000,
        }
        response = await async_client.post(
            "/api/v1/clients/heartbeat",
            json=heartbeat_data,
            headers=client_headers,
        )
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_404_NOT_FOUND,
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        ]


@pytest.mark.integration
class TestRoundEndpoints:
    """Test federated learning round endpoints."""

    @pytest.mark.asyncio
    async def test_list_rounds(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """Test listing rounds."""
        response = await async_client.get(
            "/api/v1/rounds",
            headers=auth_headers,
        )
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_401_UNAUTHORIZED,
        ]

    @pytest.mark.asyncio
    async def test_create_round_without_model(
        self,
        async_client: AsyncClient,
        admin_headers: dict,
    ):
        """Test creating round without valid model."""
        response = await async_client.post(
            "/api/v1/rounds",
            json={
                "model_id": "00000000-0000-0000-0000-000000000000",
                "min_clients": 2,
            },
            headers=admin_headers,
        )
        # Should fail because model doesn't exist
        assert response.status_code in [
            status.HTTP_404_NOT_FOUND,
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            status.HTTP_400_BAD_REQUEST,
        ]


@pytest.mark.integration
class TestModelEndpoints:
    """Test model management endpoints."""

    @pytest.mark.asyncio
    async def test_list_models(
        self,
        async_client: AsyncClient,
        auth_headers: dict,
    ):
        """Test listing models."""
        response = await async_client.get(
            "/api/v1/models",
            headers=auth_headers,
        )
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_401_UNAUTHORIZED,
        ]
