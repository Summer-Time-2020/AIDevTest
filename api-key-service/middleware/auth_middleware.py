"""Authentication middleware for ephemeral key validation."""
import logging
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse

from models.key_models import EphemeralKeyInvalidError, ServiceUnavailableError
from service.auth_service import auth_service
from config.config import config


logger = logging.getLogger(__name__)


async def auth_middleware(request: Request, call_next):
    """
    Middleware for ephemeral key authentication.

    Performs 3-step verification:
    1. Check key existence
    2. Check key expiration
    3. Check remaining request count
    Then atomically decrements the counter.

    Args:
        request: Incoming HTTP request.
        call_next: Next middleware or route handler.

    Returns:
        Response from downstream middleware or route handler.
    """
    try:
        # Extract key from header
        key_id = request.headers.get("X-Ephemeral-Key")

        if not key_id:
            # Skip auth if no key (allow public routes, but marked for future)
            pass
        else:
            # Step 1-4: Validate key (existence + expiration + remaining)
            key_info = await auth_service.validate_key(key_id)

            # Step 5: Atomically decrement counter
            new_remaining = await auth_service.decrement_remaining(key_id, key_info)

            # Inject key info into request state
            request.state.key_id = key_id
            request.state.key_info = key_info
            request.state.remaining = new_remaining

            logger.info(f"Authenticated key: {key_id}, remaining: {new_remaining}")

        # Continue to next middleware/route
        response = await call_next(request)
        return response

    except EphemeralKeyInvalidError as e:
        logger.warning(f"Invalid ephemeral key: {request.headers.get('X-Ephemeral-Key')}")
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"code": e.code, "message": e.message}
        )

    except ServiceUnavailableError as e:
        logger.error("Redis service unavailable during authentication")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"code": e.code, "message": e.message}
        )

    except Exception as e:
        logger.error(f"Unexpected error in auth middleware: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"code": "E008", "message": "Internal server error"}
        )
