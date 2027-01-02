import secrets

import pytest
from httpx import ASGITransport, AsyncClient, BasicAuth
from pydantic import ValidationError

from document_intelligence.api import create_app
from document_intelligence.config import Settings
from document_intelligence.operations import Traffic


def test_invalid_secret_and_sample_limit(monkeypatch) -> None:
    monkeypatch.setenv("DI_WORKSPACE_PASSWORD", "short")
    with pytest.raises(ValidationError) as error:
        Settings()
    assert "short" not in str(error.value)
    stats = Traffic()
    assert stats.report()["p95_ms"] is None
    stats.samples.extend([(200, float(i)) for i in range(300)])
    assert stats.report()["requests"] == 256 and stats.report()["p95_ms"] == 287


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_protected_workspace(monkeypatch, tmp_path, anyio_backend: str) -> None:
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv("DI_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("DI_WORKSPACE_PASSWORD", password)
    monkeypatch.setenv("DI_READ_ONLY", "true")
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://localhost"
    ) as c:
        assert (await c.get("/api/health")).status_code == 200
        for path in ["documents", "metrics", "options", "openapi.json"]:
            assert (await c.get("/api/" + path)).status_code == 401
        assert (await c.get("/api/documents", auth=BasicAuth("folio", "wrong"))).status_code == 401
        c.auth = BasicAuth("folio", password)
        assert (await c.get("/api/documents")).json() == []
        assert (
            await c.get("/api/documents", headers={"Sec-Fetch-Site": "same-site"})
        ).status_code == 403
        assert (await c.post("/api/documents", content=b"any")).status_code == 403
        doc = "/api/documents/doc_" + "a" * 64
        assert (await c.delete(doc)).status_code == 403
        assert (await c.post(doc + "/query", json={"question": "confidential"})).status_code == 404
        metrics = await c.get("/api/metrics")
        assert metrics.json()["requests"] == 4 and metrics.json()["client_errors"] == 3
        assert all(t not in metrics.text for t in [password, doc, "confidential"])
