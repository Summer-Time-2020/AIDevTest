"""Data models for API Key Service."""
from typing import Optional, Generic, TypeVar
from pydantic import BaseModel, Field
import time

T = TypeVar('T')


class CreateKeyRequest(BaseModel):
    """Request model for creating ephemeral key."""

    ttl_seconds: int = Field(
        ...,
        ge=0,
        le=31536000,
        description="Time to live in seconds [0, 31536000]"
    )
    max_requests: int = Field(
        ...,
        ge=1,
        le=1000000,
        description="Maximum number of requests [1, 1000000]"
    )


class KeyInfo(BaseModel):
    """Ephemeral key information model."""

    key: str = Field(..., description="Complete key string (eph_ + UUID)")
    key_id: str = Field(..., description="Key ID (eph_ + UUID)")
    max_requests: int = Field(..., description="Maximum number of requests")
    remaining: int = Field(..., description="Remaining requests")
    expire_at: int = Field(..., description="Expiration timestamp (seconds)")
    status: str = Field(..., description="Status: active/expired/exhausted")
    created_at: int = Field(..., description="Creation timestamp (seconds)")


class CreateKeyResponse(BaseModel):
    """Response model for creating ephemeral key."""

    key: str
    expire_at: int
    remaining: int


class QueryKeyResponse(BaseModel):
    """Response model for querying ephemeral key."""

    key_id: str
    expire_at: int
    max_requests: int
    remaining: int
    status: str  # active/expired/exhausted


class ApiResponse(BaseModel, Generic[T]):
    """Unified API response model."""

    code: int
    message: str
    data: Optional[T] = None


# Error codes
class ErrorCode:
    """Error code definitions."""

    INVALID_TTL = "E001"
    INVALID_MAX_REQUESTS = "E002"
    UNAUTHORIZED = "E003"
    PERMISSION_DENIED = "E004"
    KEY_NOT_FOUND = "E005"
    EPHEMERAL_KEY_INVALID = "E006"
    SERVICE_UNAVAILABLE = "E007"
    INTERNAL_ERROR = "E008"


# Exceptions
class APIError(Exception):
    """Base API error."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class InvalidTTLError(APIError):
    """Invalid TTL error."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.INVALID_TTL,
            message="INVALID_TTL",
            status_code=400
        )


class InvalidMaxRequestsError(APIError):
    """Invalid max requests error."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.INVALID_MAX_REQUESTS,
            message="INVALID_MAX_REQUESTS",
            status_code=400
        )


class UnauthorizedError(APIError):
    """Unauthorized error."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.UNAUTHORIZED,
            message="UNAUTHORIZED",
            status_code=401
        )


class PermissionDeniedError(APIError):
    """Permission denied error."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.PERMISSION_DENIED,
            message="PERMISSION_DENIED",
            status_code=403
        )


class KeyNotFoundError(APIError):
    """Key not found error."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.KEY_NOT_FOUND,
            message="KEY_NOT_FOUND",
            status_code=404
        )


class EphemeralKeyInvalidError(APIError):
    """Ephemeral key invalid error (not found/expired/exhausted)."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.EPHEMERAL_KEY_INVALID,
            message="EPHEMERAL_KEY_INVALID",
            status_code=403
        )


class ServiceUnavailableError(APIError):
    """Service unavailable error (Redis down)."""

    def __init__(self):
        super().__init__(
            code=ErrorCode.SERVICE_UNAVAILABLE,
            message="SERVICE_UNAVAILABLE",
            status_code=503
        )


class InternalError(APIError):
    """Internal server error."""

    def __init__(self, message: str = "INTERNAL_ERROR"):
        super().__init__(
            code=ErrorCode.INTERNAL_ERROR,
            message=message,
            status_code=500
        )
