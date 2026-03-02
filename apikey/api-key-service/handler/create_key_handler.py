"""Handler for creating ephemeral keys."""
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from models.key_models import (
    CreateKeyRequest, CreateKeyResponse,
    InvalidTTLError, InvalidMaxRequestsError,
    ServiceUnavailableError, InternalError
)
from service.key_service import key_service


logger = logging.getLogger(__name__)


async def create_key(request: CreateKeyRequest) -> CreateKeyResponse:
    """
    Create a new ephemeral key with specified TTL and max requests.

    Args:
        request: Key creation request with TTL and max_requests.

    Returns:
        CreateKeyResponse with key, expire_at, and remaining.

    Raises:
        HTTPException: If validation fails or service error occurs.
    """
    try:
        result = await key_service.create_key(request)
        logger.info(f"Successfully created ephemeral key: {result.key}")
        return result

    except InvalidTTLError as e:
        logger.warning(f"Invalid TTL: {request.ttl_seconds}")
        raise HTTPException(
            status_code=400,
            detail={"code": e.code, "message": e.message}
        )

    except InvalidMaxRequestsError as e:
        logger.warning(f"Invalid max_requests: {request.max_requests}")
        raise HTTPException(
            status_code=400,
            detail={"code": e.code, "message": e.message}
        )

    except ServiceUnavailableError as e:
        logger.error("Redis service unavailable")
        raise HTTPException(
            status_code=503,
            detail={"code": e.code, "message": e.message}
        )

    except InternalError as e:
        logger.error(f"Internal error creating key: {e}")
        raise HTTPException(
            status_code=500,
            detail={"code": e.code, "message": e.message}
        )

    except Exception as e:
        logger.error(f"Unexpected error creating key: {e}")
        raise HTTPException(
            status_code=500,
            detail={"code": "E008", "message": str(e)}
        )
