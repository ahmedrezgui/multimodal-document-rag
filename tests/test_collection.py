from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from document_intelligence.api import create_app
from document_intelligence.registry import Registry


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_explicit_collection(
    tmp_path: Path, corpus: Path, monkeypatch, anyio_backend: str
) -> None:
    monkeypatch.setenv("DI_STORAGE_DIR", str(tmp_path))
    db = Registry(tmp_path)
    ids = [
        db.add((corpus / name).read_bytes(), name).id
        for name in ["atlas.pdf", "orion.pdf", "delta-smoke.pdf"]
    ]
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://localhost"
    ) as c:

        async def run(keys, question="Atlas Orion", k=5):
            return await c.post(
                "/api/collection/query", json={"document_ids": keys, "question": question, "k": k}
            )

        both = await run(ids[:2])
        assert both.status_code == 200 and both.headers["cache-control"] == "no-store"
        hits = both.json()
        assert {h["document_id"] for h in hits if h["page"] == 1} == set(ids[:2])
        assert all(h["id"].startswith(h["document_id"] + ":p") for h in hits)
        assert hits == (await run(ids[:2][::-1])).json()
        assert hits[:1] == (await run(ids[:2], k=1)).json()
        assert not (await run(ids[1:], "Burst")).json()
        for keys in [ids[:1], ids * 2, [ids[0]] * 2, ["bad", ids[0]]]:
            assert (await run(keys)).status_code == 422
        assert db.delete(ids[0])
        assert (await run(ids[:2])).status_code == 404
