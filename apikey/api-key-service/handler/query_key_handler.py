"""Handler for querying ephemeral keys."""
import logging
from fastapi import HTTPException

from models.key_models import (
    QueryKeyResponse,
    KeyNotFoundError,
    ServiceUnavailableError,
    InternalError
)
from service.key_service import key_service


logger = logging.getLogger(__name__)


async def query_key(key_id: str) -> QueryKeyResponse:
    """
    Query ephemeral key information.

    Args:
        key_id: Key ID to query.

    Returns:
        QueryKeyResponse with key information.

    Raises:
        HTTPException: If key not found or service error occurs.
    """
    try:
        result = await key_service.query_key(key_id)
        logger.info(f"Successfully queried ephemeral key: {key_id}")
        return result

    except KeyNotFoundError as e:
        logger.warning(f"Key not found: {key_id}")
        raise HTTPException(
            status_code=404,
            detail={"code": e.code, "message": e.message}
        )

    except ServiceUnavailableError as e:
        logger.error("Redis service unavailable")
        raise HTTPException(
            status_code=503,
            detail={"code": e.code, "message": e.message}
        )

    except InternalError as e:
        logger.error(f"Internal error querying key {key_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={"code": e.code, "message": e.message}
        )

    except Exception as e:
        logger.error(f"Unexpected error querying key {key_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={"code": "E008", "message": str(e)}
        )
