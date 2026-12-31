"""
Blast — Global Error Handler Middleware
Catches all unhandled exceptions and returns consistent JSON responses.
"""
import logging
import traceback
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("blast.errors")


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Global exception handler that returns consistent JSON error responses."""

    async def dispatch(self, request: Request, call_next):
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
            # Log the full traceback
            logger.error(
                f"Unhandled exception on {request.method} {request.url.path}: "
                f"{type(exc).__name__}: {str(exc)}\n{traceback.format_exc()}"
            )

            # Determine status code
            status_code = getattr(exc, "status_code", status.HTTP_500_INTERNAL_SERVER_ERROR)

            return JSONResponse(
                status_code=status_code,
                content={
                    "success": False,
                    "error": str(exc) if status_code < 500 else "Internal server error",
                    "code": status_code,
                    "path": str(request.url.path),
                },
            )


async def http_exception_handler(request: Request, exc):
    """Handle HTTPException globally."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "code": exc.status_code,
            "path": str(request.url.path),
        },
    )


async def validation_exception_handler(request: Request, exc):
    """Handle Pydantic validation errors."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": " → ".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        })

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "error": "Validation failed",
            "details": errors,
            "code": 422,
            "path": str(request.url.path),
        },
    )
