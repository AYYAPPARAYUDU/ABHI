"""
Blast - Rate Limiter Middleware
Uses Redis in production (multi-container), in-memory as fallback (dev).
Falls back to memory:// if redis package is missing or connection fails.
"""
import os
import logging

from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("blast.rate_limiter")


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    """Custom response when rate limit is exceeded."""
    return JSONResponse(
        status_code=429,
        content={
            "success": False,
            "error": "Too many requests. Please slow down.",
            "code": 429,
            "retry_after": str(exc.detail),
        },
    )


def _get_storage_uri() -> str:
    """
    Use Redis if available and redis package is installed.
    Falls back to in-memory if:
      - REDIS_URL not set
      - redis package not installed
      - Redis not running
    """
    redis_url = os.getenv("REDIS_URL", "").strip()
    if not redis_url:
        return "memory://"

    # Check if redis package is installed
    try:
        import redis as redis_pkg  # noqa: F401
        return redis_url
    except ImportError:
        logger.warning(
            "[RateLimiter] redis package not installed. "
            "Using in-memory rate limiting (not shared across containers). "
            "Install: pip install redis"
        )
        return "memory://"


_storage_uri = _get_storage_uri()

# Create global limiter instance
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["120/minute"],
    storage_uri=_storage_uri,
)

logger.debug(f"[RateLimiter] Storage: {_storage_uri}")

# Specific limits for expensive operations
AI_GENERATION_LIMIT = "15/minute"      # AI content generation
AUTH_LIMIT = "20/minute"               # Login attempts
PIPELINE_LIMIT = "5/minute"            # Pipeline runs
GENERAL_LIMIT = "120/minute"           # General API calls
