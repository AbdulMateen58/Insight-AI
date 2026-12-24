import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(async_client: AsyncClient):
    """Verifies that GET /api/v1/health returns HTTP 200 and valid schema."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["app_name"] == "InsightAI Analytics Engine"
    assert data["version"] == "0.1.0"
    assert "python_version" in data
    assert "timestamp" in data
    assert "environment" in data
    assert "debug_mode" in data


@pytest.mark.asyncio
async def test_root_endpoint(async_client: AsyncClient):
    """Verifies that GET / returns HTTP 200 and API discovery links."""
    response = await async_client.get("/")
    assert response.status_code == 200

    data = response.json()
    assert "name" in data
    assert "docs" in data
    assert data["health"] == "/api/v1/health"


@pytest.mark.asyncio
async def test_structured_404_error(async_client: AsyncClient):
    """Verifies that unknown routes return the standardized ErrorResponse envelope."""
    response = await async_client.get("/api/v1/unknown-endpoint-xyz")
    assert response.status_code == 404

    data = response.json()
    assert data["success"] is False
    assert "error" in data
    assert data["error"]["code"] == "HTTP_404"
    assert "Not Found" in data["error"]["message"]
