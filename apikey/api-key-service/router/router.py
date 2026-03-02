"""Router for API key service endpoints."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from handler.create_key_handler import create_key
from handler.query_key_handler import query_key


# Create router
router = APIRouter()


@router.post("/api/v1/ephemeral-keys", response_model=JSONResponse)
async def create_ephemeral_key(request: dict):
    """
    Create a new ephemeral key.

    Creates a temporary API key with specified TTL and max request limit.
    Returns the key ID, expiration time, and remaining requests.

    Request body:
        {
            "ttl_seconds": int,      # Valid for N seconds [0, 31536000]
            "max_requests": int       # Maximum requests allowed [1, 1000000]
        }

    Returns:
        {
            "code": 200,
            "message": "success",
            "data": {
                "key": "eph_uuid",
                "expire_at": 1709251800,
                "remaining": 100
            }
        }
    """
    from models.key_models import CreateKeyRequest
    from fastapi import Body

    # Validate request format
    try:
        req = CreateKeyRequest(**request)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail={"code": "E001", "message": "Invalid request format", "detail": str(e)}
        )

    response = await create_key(req)
    return JSONResponse(
        status_code=200,
        content={"code": 200, "message": "success", "data": response.dict()}
    )


@router.get("/api/v1/ephemeral-keys/{key_id}", response_model=JSONResponse)
async def get_ephemeral_key_info(key_id: str):
    """
    Query ephemeral key information.

    Returns the status and remaining information for a specific key.

    Path parameters:
        key_id: str - Key ID (eph_ + UUID)

    Returns:
        {
            "code": 200,
            "message": "success",
            "data": {
                "key_id": "eph_uuid",
                "expire_at": 1709251800,
                "max_requests": 100,
                "remaining": 50,
                "status": "active"  # active/expired/exhausted
            }
        }
    """
    response = await query_key(key_id)
    return JSONResponse(
        status_code=200,
        content={"code": 200, "message": "success", "data": response.dict()}
    )
