"""HTTP entry point for the document intelligence service."""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Literal

from fastapi import FastAPI, Response
from pydantic import BaseModel

from document_intelligence.config import Environment, Settings

logger = logging.getLogger("uvicorn.error")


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

    @app.get("/api/health")
    async def check_health(response: Response) -> Health:
        """Report process liveness without consulting external dependencies."""
        response.headers["Cache-Control"] = "no-store"
        return health

    return app
