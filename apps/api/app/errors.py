"""Stable error shapes: no secrets and no untrusted prompt content."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        retry_guidance: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retry_guidance = retry_guidance


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
            "correlation_id": getattr(request.state, "correlation_id", "unknown"),
            "retry_guidance": exc.retry_guidance,
        },
    )


async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict):
        content = dict(detail)
        content.setdefault(
            "correlation_id", getattr(request.state, "correlation_id", "unknown")
        )
    else:
        content = {
            "code": "HTTP_ERROR",
            "message": str(detail),
            "correlation_id": getattr(request.state, "correlation_id", "unknown"),
        }
    return JSONResponse(status_code=exc.status_code, content=content)


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "code": "VALIDATION_ERROR",
            "message": "Request body or parameters are invalid.",
            "correlation_id": getattr(request.state, "correlation_id", "unknown"),
            "retry_guidance": "Check field names and types, then resubmit.",
        },
    )


async def correlation_middleware(request: Request, call_next):
    header = request.headers.get("x-correlation-id")
    correlation = header or uuid.uuid4().hex[:12]
    request.state.correlation_id = correlation
    response = await call_next(request)
    response.headers["X-Correlation-Id"] = correlation
    return response
