import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from document_intelligence.api import create_app
from document_intelligence.ingestion import MAX_BYTES, IngestionError
from document_intelligence.registry import Registry

pytestmark = pytest.mark.anyio
URL = "/api/documents"
PDF = {"content-type": "application/pdf"}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setenv("DI_STORAGE_DIR", str(tmp_path))
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://localhost"
    ) as http:
        yield http


async def test_upload_and_list(client: AsyncClient, corpus: Path, tmp_path: Path) -> None:
    assert (await client.get(URL)).json() == []
    response = await client.post(
        URL,
        content=(corpus / "atlas.pdf").read_bytes(),
        headers={**PDF, "x-document-name": "t%C3%A9l%C3%A9.pdf"},
    )
    assert response.status_code == 200
    summary = response.json()
    assert summary["name"] == "télé.pdf"
    assert summary["pages"] == 3
    assert summary["warnings"] == {"3": "no_text"}
    assert Registry(tmp_path).get(summary["id"]) is not None
    listing = await client.get(URL)
    assert listing.headers["cache-control"] == "no-store"
    assert listing.json() == [summary]
    assert "Drift" not in listing.text


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 415),
        (PDF, 422),
        ({**PDF, "x-document-name": "..%2Ffile.pdf"}, 422),
        ({**PDF, "content-length": str(MAX_BYTES + 1)}, 413),
        ({**PDF, "sec-fetch-site": "cross-site"}, 403),
        ({**PDF, "host": "other.example"}, 400),
    ],
)
async def test_bad_uploads(client: AsyncClient, headers: dict, status: int) -> None:
    response = await client.post(URL, content=b"confidential", headers=headers)
    assert response.status_code == status
    assert "confidential" not in response.text
    assert (await client.get(URL)).json() == []


async def test_stream_limit(client: AsyncClient) -> None:
    async def stream() -> AsyncIterator[bytes]:
        yield b"x" * MAX_BYTES
        yield b"y"

    result = await client.post(URL, headers=PDF, content=stream())
    assert result.status_code == 413


async def test_busy_and_recovery(client: AsyncClient) -> None:
    started, release = asyncio.Event(), asyncio.Event()

    async def stream() -> AsyncIterator[bytes]:
        started.set()
        await release.wait()
        yield b"invalid"

    first = asyncio.create_task(client.post(URL, headers=PDF, content=stream()))
    await asyncio.wait_for(started.wait(), timeout=2)
    assert (await client.post(URL, headers=PDF, content=b"")).status_code == 429
    release.set()
    assert (await first).status_code == 422
    assert (await client.post(URL, headers=PDF, content=b"")).status_code == 422


async def test_timeout_is_actionable(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise IngestionError("timeout")

    monkeypatch.setattr(Registry, "add", fail)
    response = await client.post(URL, headers=PDF, content=b"%PDF-")
    assert response.status_code == 504
    assert response.json() == {"detail": "timeout"}
