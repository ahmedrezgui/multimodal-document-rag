from importlib.metadata import version

import pytest
from httpx import ASGITransport, AsyncClient

from document_intelligence.api import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize("environment", ["development", "test", "production"])
async def test_health_and_schema(environment: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DI_ENVIRONMENT", environment)
    transport = ASGITransport(app=create_app())
    async with AsyncClient(transport=transport, base_url="http://localhost") as client:
        response = await client.get("/api/health", headers={"Origin": "https://example.org"})
        assert response.status_code == 200
        assert response.json() == {
            "status": "ok",
            "version": version("document-intelligence"),
            "environment": environment,
        }
        assert response.headers["cache-control"] == "no-store"
        assert "access-control-allow-origin" not in response.headers

        schema = await client.get("/api/openapi.json")
        if environment == "development":
            assert schema.status_code == 200
            assert "/api/health" in schema.json()["paths"]
        else:
            assert schema.status_code == 404
        assert (await client.post("/api/health")).status_code == 405
