"""Local document endpoints with bounded, single-file PDF uploads."""

import asyncio
from urllib.parse import unquote

from fastapi import APIRouter, Header, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from document_intelligence.ingestion import MAX_BYTES, IngestionError
from document_intelligence.registry import Registry, StorageError, Summary


async def read_pdf(request: Request) -> bytes:
    if request.headers.get("content-type", "").lower() != "application/pdf":
        raise HTTPException(415, "expected_pdf")
    length = request.headers.get("content-length")
    if length is not None:
        if not length.isdecimal() or len(length) > 12:
            raise HTTPException(400, "invalid_length")
        if int(length) > MAX_BYTES:
            raise HTTPException(413, "too_large")
    data = bytearray()
    try:
        async with asyncio.timeout(20):
            async for part in request.stream():
                if len(data) + len(part) > MAX_BYTES:
                    raise HTTPException(413, "too_large")
                data.extend(part)
    except TimeoutError as exc:
        raise HTTPException(408, "upload_timeout") from exc
    return bytes(data)


def document_routes(registry: Registry, *, read_only: bool = False) -> APIRouter:
    router = APIRouter(prefix="/api/documents")
    upload_slot = asyncio.Lock()

    @router.get("")
    def recent(response: Response) -> list[Summary]:
        """Return the latest 50 document summaries without raw text."""
        response.headers["Cache-Control"] = "no-store"
        try:
            return registry.recent()
        except StorageError as exc:
            raise HTTPException(503, "storage_unavailable") from exc

    @router.post(
        "",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
            }
        },
    )
    async def upload(
        request: Request,
        response: Response,
        x_document_name: str = Header(default="document.pdf"),
    ) -> Summary:
        """Import one raw PDF. The optional display name is percent-encoded UTF-8."""
        response.headers["Cache-Control"] = "no-store"
        if read_only:
            raise HTTPException(403, "read_only")
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403, "cross_site")
        if upload_slot.locked():
            raise HTTPException(429, "busy")
        async with upload_slot:
            data = await read_pdf(request)
            try:
                return await run_in_threadpool(registry.add, data, unquote(x_document_name))
            except StorageError as exc:
                raise HTTPException(503, "storage_unavailable") from exc
            except IngestionError as exc:
                status = {"timeout": 504, "worker_failed": 503, "memory_limit": 503}.get(
                    str(exc), 422
                )
                raise HTTPException(status, str(exc)) from exc

    return router
