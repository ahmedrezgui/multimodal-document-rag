"""HTTP entry point for the document intelligence service."""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from document_intelligence.config import Environment, Settings
from document_intelligence.documents import document_routes
from document_intelligence.operations import Traffic, Workspace
from document_intelligence.questions import question_routes
from document_intelligence.registry import Registry

logger = logging.getLogger("uvicorn.error")


class QueryLimit:
    """Require bounded JSON before FastAPI buffers a query body."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].rstrip("/").endswith(("/query", "/regions")):
            length = dict(scope["headers"]).get(b"content-length", b"")
            if not length.isdigit() or len(length) > 5 or int(length) > 8192:
                await JSONResponse({"detail": "query_size"}, 413)(scope, receive, send)
                return
        await self.app(scope, receive, send)


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    environment: Environment


def create_app() -> FastAPI:
    settings = Settings()
    health = Health(version=version("document-intelligence"), environment=settings.environment)
    development = settings.environment == "development"

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info(json.dumps({"event": "service_started", **health.model_dump()}))
        yield

    app = FastAPI(
        title="Document Intelligence",
        version=health.version,
        openapi_url="/api/openapi.json" if development else None,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "invalid_request"}, 422)

    traffic = Traffic()
    app.add_middleware(QueryLimit)
    app.add_middleware(Workspace, settings=settings, traffic=traffic)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    store = Registry(settings.storage_dir)
    app.include_router(document_routes(store, read_only=settings.read_only))
    app.include_router(question_routes(store, settings))

    @app.get("/api/metrics")
    async def metrics(response: Response) -> dict:
        response.headers["Cache-Control"] = "no-store"
        return traffic.report()

    @app.get("/api/health")
    async def check_health(response: Response) -> Health:
        """Report process liveness without consulting external dependencies."""
        response.headers["Cache-Control"] = "no-store"
        return health

    return app
