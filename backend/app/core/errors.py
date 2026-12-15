"""Every error leaves the API in the same shape (RFC 9457)."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

logger = logging.getLogger("app")


def problem(
    status: int,
    detail: str,
    request_id: str | None = None,
    headers: dict[str, str] | None = None,
    **extra: object,
) -> JSONResponse:
    body = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        "request_id": request_id,
        **extra,
    }
    return JSONResponse(
        body, status_code=status, headers=headers, media_type="application/problem+json"
    )


def _request_id(request: Request) -> str | None:
    return request.scope.get("request_id")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return problem(exc.status_code, exc.detail, _request_id(request), exc.headers)

    @app.exception_handler(RequestValidationError)
    def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Never send the input back: it may be a password.
        errors = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()
        ]
        return problem(422, "The request is not valid.", _request_id(request), errors=errors)

    @app.exception_handler(OperationalError)
    @app.exception_handler(PoolTimeoutError)
    def database_unavailable(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "database unavailable",
            exc_info=(type(exc), exc, exc.__traceback__),
            extra={"request_id": _request_id(request)},
        )
        return problem(503, "The database is unavailable.", _request_id(request))
