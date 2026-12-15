"""Checks that apply to every request, before it reaches a route."""

import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import problem

logger = logging.getLogger("app.request")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Nginx sends its own id, so one request can be followed through both logs.
# Only this exact shape is accepted: anything else could be used to forge log lines.
REQUEST_ID_PATTERN = re.compile(r"[0-9a-f]{32}")


class RequestContextMiddleware:
    """Request id, one log line per request, safe headers, and a last-resort error."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get("x-request-id", "")
        request_id = incoming if REQUEST_ID_PATTERN.fullmatch(incoming) else uuid.uuid4().hex
        scope["request_id"] = request_id
        client = scope["client"][0] if scope.get("client") else None
        started = time.perf_counter()
        status = None

        async def send_wrapper(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            logger.exception("unhandled error", extra={"request_id": request_id})
            if status is None:
                response = problem(500, "Something went wrong.", request_id)
                await response(scope, receive, send_wrapper)
        finally:
            logger.info(
                "request",
                extra={
                    "request_id": request_id,
                    "client": client,
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )


class RequestGuardMiddleware:
    """For requests that change data: check the origin, body size and content type."""

    def __init__(self, app: ASGIApp, allowed_origins: frozenset[str], max_body_bytes: int) -> None:
        self.app = app
        self.allowed_origins = allowed_origins
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in UNSAFE_METHODS:
            await self.app(scope, receive, send)
            return

        async def reject(status: int, detail: str) -> None:
            await problem(status, detail, scope.get("request_id"))(scope, receive, send)

        headers = Headers(scope=scope)
        if headers.get("origin") not in self.allowed_origins:
            await reject(403, "Requests from this origin are not allowed.")
            return

        body = bytearray()
        more = True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > self.max_body_bytes:
                await reject(413, "The request body is too large.")
                return
            more = message.get("more_body", False)

        content_type = headers.get("content-type", "").split(";")[0].strip().lower()
        if body and content_type != "application/json":
            await reject(415, "The request body must be JSON.")
            return

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
