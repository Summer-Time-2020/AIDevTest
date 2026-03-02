"""Unit tests for authentication middleware."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from models.key_models import KeyInfo
from service.auth_service import auth_service
from middleware.auth_middleware import auth_middleware


@pytest.fixture
def mock_request():
    """Create mock FastAPI request."""
    request = MagicMock(spec=Request)
    request.headers = {}
    request.state = MagicMock()
    return request


@pytest.fixture
def mock_call_next():
    """Mock call_next function."""
    async def _call_next(req):
        response = MagicMock()
        response.status_code = 200
        return response
    return _call_next


@pytest.fixture
def mock_auth_service():
    """Mock auth service."""
    with patch.object(auth_service, 'validate_key', new_callable=AsyncMock) as mock_validate, \
         patch.object(auth_service, 'decrement_remaining', new_callable=AsyncMock) as mock_decr:
        yield mock_validate, mock_decr


class TestAuthMiddleware:
    """Test suite for authentication middleware."""

    @pytest.mark.asyncio
    async def test_valid_key(self, mock_request, mock_call_next, mock_auth_service):
        """Test middleware with valid key."""
        mock_validate, mock_decr = mock_auth_service
        key_id = "eph_valid_key"
        key_info = KeyInfo(
            key=key_id,
            key_id=key_id,
            max_requests=100,
            remaining=50,
            expire_at=9999999999,
            status="active",
            created_at=1234567890
        )

        mock_request.headers["X-Ephemeral-Key"] = key_id
        mock_validate.return_value = key_info
        mock_decr.return_value = 49

        response = await auth_middleware(mock_request, mock_call_next)

        assert response.status_code == 200
        assert mock_request.state.key_id == key_id
        assert mock_request.state.remaining == 49
        mock_validate.assert_called_once_with(key_id)
        mock_decr.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_key_header(self, mock_request, mock_call_next):
        """Test middleware without key header (should pass through)."""
        response = await auth_middleware(mock_request, mock_call_next)
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_invalid_key(self, mock_request, mock_call_next, mock_auth_service):
        """Test middleware with invalid key returns 403."""
        mock_validate, _ = mock_auth_service
        key_id = "eph_invalid"

        mock_request.headers["X-Ephemeral-Key"] = key_id

        with patch("middleware.auth_middleware.EphemeralKeyInvalidError") as MockError:
            mock_validate.side_effect = Exception("INVALID")
            response = await auth_middleware(mock_request, mock_call_next)
            assert isinstance(response, JSONResponse)
            assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_expired_key(self, mock_request, mock_call_next, mock_auth_service):
        """Test middleware with expired key returns 403."""
        mock_validate, _ = mock_auth_service
        key_id = "eph_expired"

        mock_request.headers["X-Ephemeral-Key"] = key_id

        with patch("middleware.auth_middleware.EphemeralKeyInvalidError") as MockError:
            mock_validate.side_effect = Exception("EXPIRED")
            response = await auth_middleware(mock_request, mock_call_next)
            assert isinstance(response, JSONResponse)
            assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_service_unavailable(self, mock_request, mock_call_next, mock_auth_service):
        """Test middleware when Redis is unavailable returns 503."""
        mock_validate, _ = mock_auth_service
        key_id = "eph_any"

        mock_request.headers["X-Ephemeral-Key"] = key_id

        with patch("middleware.auth_middleware.ServiceUnavailableError") as MockError:
            mock_validate.side_effect = Exception("REDIS_DOWN")
            response = await auth_middleware(mock_request, mock_call_next)
            assert isinstance(response, JSONResponse)
            assert response.status_code == 503

    @pytest.mark.asyncio
    async def test_internal_error(self, mock_request, mock_call_next, mock_auth_service):
        """Test middleware with internal error returns 500."""
        mock_validate, _ = mock_auth_service
        key_id = "eph_any"

        mock_request.headers["X-Ephemeral-Key"] = key_id
        mock_validate.side_effect = Exception("Unexpected error")

        response = await auth_middleware(mock_request, mock_call_next)
        assert isinstance(response, JSONResponse)
        assert response.status_code == 500
