"""Local workspace access and fixed-size, content-free HTTP measurements."""

from base64 import b64encode
from collections import deque
from math import ceil
from secrets import compare_digest
from statistics import median
from time import perf_counter

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from document_intelligence.config import Settings


class Traffic:
    """Record bounded samples on the ASGI event loop, without request identifiers."""

    def __init__(self) -> None:
        self.samples: deque[tuple[int, float]] = deque(maxlen=256)

    def report(self) -> dict:
        times = sorted(ms for _, ms in self.samples)
        return {
            "requests": len(times),
            "client_errors": sum(400 <= s < 500 for s, _ in self.samples),
            "server_errors": sum(s >= 500 for s, _ in self.samples),
            "p50_ms": round(median(times), 3) if times else None,
            "p95_ms": round(times[ceil(0.95 * len(times)) - 1], 3) if times else None,
        }


class Workspace:
    def __init__(self, app: ASGIApp, settings: Settings, traffic: Traffic) -> None:
        self.app = app
        self.traffic = traffic
        secret = settings.workspace_password
        self.credential = (
            b64encode(("folio:" + secret.get_secret_value()).encode()) if secret else None
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/api/health":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        if headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
            await JSONResponse({"detail": "cross_site"}, 403)(scope, receive, send)
            return
        if self.credential:
            scheme, _, value = headers.get("authorization", "").partition(" ")
            if scheme.lower() != "basic" or not compare_digest(value.encode(), self.credential):
                await JSONResponse(
                    {"detail": "authentication_required"},
                    401,
                    headers={
                        "WWW-Authenticate": 'Basic realm="Folio"',
                        "Cache-Control": "no-store",
                    },
                )(scope, receive, send)
                return
        start = perf_counter()
        status = 500

        async def observe(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, observe)
        finally:
            if scope["path"] != "/api/metrics":
                self.traffic.samples.append((status, 1000 * (perf_counter() - start)))
