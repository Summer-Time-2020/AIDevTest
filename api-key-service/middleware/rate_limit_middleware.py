"""Rate limiting middleware for preventing API abuse."""
import logging
from fastapi import Request
from fastapi.responses import JSONResponse

from models.key_models import ServiceUnavailableError
from service.rate_limit_service import rate_limit_service
from config.config import config


logger = logging.getLogger(__name__)


async def rate_limit_middleware(request: Request, call_next):
    """
    Middleware for rate limiting based on IP and Key.

    Implements token bucket algorithm with configurable limits:
    - IP-based limiting: Requests per IP address
    - Key-based limiting: Requests per ephemeral key

    Args:
        request: Incoming HTTP request.
        call_next: Next middleware or route handler.

    Returns:
        Response from downstream middleware or route handler, or
        rate limit error response.
    """
    try:
        if not config.RATE_LIMIT_ENABLED:
            # Rate limiting disabled, continue
            return await call_next(request)

        # Get client IP (handling proxies)
        ip_address = request.client.host
        if not ip_address:
            ip_address = request.headers.get("X-Forwarded-For", "unknown").split(",")[0].strip()

        # Get key ID if present
        key_id = request.headers.get("X-Ephemeral-Key")

        # Check rate limits
        allowed, reason = await rate_limit_service.check_rate_limit(ip_address, key_id)

        if not allowed:
            logger.warning(f"Rate limit exceeded for IP: {ip_address}, Key: {key_id}")
            return JSONResponse(
                status_code=429,
                content={"code": "E007", "message": "RATE_LIMIT_EXCEEDED", "detail": reason}
            )

        # Continue to next middleware/route
        response = await call_next(request)
        return response

    except ServiceUnavailableError as e:
        logger.error("Redis service unavailable during rate limiting")
        return JSONResponse(
            status_code=503,
            content={"code": e.code, "message": e.message}
        )

    except Exception as e:
        logger.error(f"Unexpected error in rate limit middleware: {e}")
        # Don't block requests if rate limiting fails - fail open
        return await call_next(request)
