"""Document-scoped search, page rendering and explicit deletion."""

import asyncio
from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from starlette.concurrency import run_in_threadpool

from document_intelligence.answers import (
    Answer,
    AnswerMode,
    Extract,
    Generator,
    LocalGenerator,
    TableLookup,
    answer,
    linked,
)
from document_intelligence.collection import ScopedHit, Selection, collect
from document_intelligence.config import Settings
from document_intelligence.ingestion import IngestionError
from document_intelligence.local import LocalModels, ModelError
from document_intelligence.registry import Registry, StorageError
from document_intelligence.render import Region, locate, render
from document_intelligence.retrieval import Hit
from document_intelligence.search import Mode, Search

DocumentId = Annotated[str, Path(pattern=r"^doc_[0-9a-f]{64}$")]
PRIVATE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    method: Mode = "bm25"
    k: int = Field(default=3, ge=1, le=10)
    answer_mode: AnswerMode = "extract"


class RegionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terms: list[Annotated[str, StringConstraints(min_length=1, max_length=64)]] = Field(
        max_length=6
    )


class Trace(BaseModel):
    prepare_ms: float
    rank_ms: float
    answer_ms: float
    spans: int
    pages: int
    tokens: int


class Result(BaseModel):
    trace: Trace
    document_id: str
    evidence: list[Hit]
    answer: Answer | None


def ask(store: Registry, doc_id: str, query: Query) -> Result:
    start = perf_counter()
    search = Search(store, doc_id, query.method)
    prepared = perf_counter()
    hits = search.query(query.question, query.k)
    ranked = perf_counter()
    tokens = search.models.tokens if search.models else 0
    response = None
    if query.answer_mode == "linked":
        response = linked(query.question, hits)
    elif query.answer_mode != "none":
        generator: Generator = Extract()
        if query.answer_mode == "local":
            generation = LocalModels()
            generator = LocalGenerator(generation, store, doc_id)
        elif query.answer_mode == "lookup":
            generator = TableLookup()
        response = answer(query.question, hits, generator)
        if query.answer_mode == "local":
            tokens += generation.tokens
    trace = Trace(
        prepare_ms=(prepared - start) * 1000,
        rank_ms=(ranked - prepared) * 1000,
        answer_ms=(perf_counter() - ranked) * 1000 if response else 0,
        spans=len(search.index.spans),
        pages=len(search.index.doc.pages),
        tokens=tokens,
    )
    return Result(document_id=doc_id, evidence=hits, answer=response, trace=trace)


def question_routes(store: Registry, settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/api")
    compute = asyncio.Lock()

    @router.get("/options")
    def options() -> dict[str, bool]:
        return {"local_models": settings.local_models, "read_only": settings.read_only}

    @router.post("/documents/{doc_id}/query")
    async def query(doc_id: DocumentId, request: Query, response: Response) -> Result:
        if compute.locked():
            raise HTTPException(429, "busy")
        response.headers.update(PRIVATE)
        async with compute:
            try:
                return await run_in_threadpool(ask, store, doc_id, request)
            except ModelError as exc:
                raise HTTPException(503, str(exc)) from exc
            except IngestionError as exc:
                raise HTTPException(
                    404 if str(exc) == "document_not_found" else 422, str(exc)
                ) from exc
            except StorageError as exc:
                raise HTTPException(503, "storage_unavailable") from exc

    @router.post("/collection/query")
    async def collection(request: Selection, response: Response) -> list[ScopedHit]:
        if compute.locked():
            raise HTTPException(429, "busy")
        response.headers.update(PRIVATE)
        async with compute:
            try:
                return await run_in_threadpool(collect, store, request)
            except IngestionError as exc:
                raise HTTPException(
                    404 if str(exc) == "document_not_found" else 422, str(exc)
                ) from exc
            except StorageError as exc:
                raise HTTPException(503, "storage_unavailable") from exc

    @router.get("/documents/{doc_id}/pages/{number}", response_class=Response)
    async def page(doc_id: DocumentId, number: int) -> Response:
        if compute.locked():
            raise HTTPException(429, "busy")
        async with compute:
            try:
                image = await run_in_threadpool(render, store, doc_id, number)
            except IngestionError as exc:
                raise HTTPException(404 if str(exc) == "page_not_found" else 422, str(exc)) from exc
            except StorageError as exc:
                raise HTTPException(503, "storage_unavailable") from exc
        return Response(image, media_type="image/png", headers=PRIVATE)

    @router.post("/documents/{doc_id}/pages/{number}/regions")
    async def page_regions(
        doc_id: DocumentId, number: int, request: RegionRequest, response: Response
    ) -> list[Region]:
        response.headers.update(PRIVATE)
        if compute.locked():
            raise HTTPException(429, "busy")
        async with compute:
            try:
                return await run_in_threadpool(locate, store, doc_id, number, request.terms)
            except IngestionError as exc:
                raise HTTPException(404 if str(exc) == "page_not_found" else 422, str(exc)) from exc
            except StorageError as exc:
                raise HTTPException(503, "storage_unavailable") from exc

    @router.delete("/documents/{doc_id}", status_code=204)
    def delete(doc_id: DocumentId) -> Response:
        if settings.read_only:
            raise HTTPException(403, "read_only")
        try:
            if not store.delete(doc_id):
                raise HTTPException(404, "document_not_found")
        except StorageError as exc:
            raise HTTPException(503, "storage_unavailable") from exc
        return Response(status_code=204)

    return router
