"""Structured API errors — one response shape for every expected failure."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """An expected failure at the HTTP boundary, carrying its own status."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def register_exception_handlers(app: FastAPI) -> None:
    """Translate ``ApiError`` into ``{"code": ..., "message": ...}``."""

    @app.exception_handler(ApiError)
    async def _handle_api_error(request: Request, exc: Exception) -> JSONResponse:
        error = exc if isinstance(exc, ApiError) else ApiError(500, "INTERNAL_ERROR", "unexpected")
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "message": error.message},
        )
