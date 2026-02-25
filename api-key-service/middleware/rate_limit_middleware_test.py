"""Unit tests for rate limiting middleware."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import Request
from fastapi.responses import JSONResponse

from service.rate_limit_service import rate_limit_service
from middleware.rate_limit_middleware import rate_limit_middleware


@pytest.fixture
def mock_request():
    """Create mock FastAPI request."""
    request = MagicMock(spec=Request)
    request.client = MagicMock()
    request.client.host = "127.0.0.1"
    request.headers = {}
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
def mock_rate_limit_service():
    """Mock rate limit service."""
    with patch.object(rate_limit_service, 'check_rate_limit', new_callable=AsyncMock) as mock:
        yield mock


class TestRateLimitMiddleware:
    """Test suite for rate limiting middleware."""

    @pytest.mark.asyncio
    async def test_within_limits(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test request within rate limits is allowed."""
        mock_rate_limit_service.return_value = (True, None)

        response = await rate_limit_middleware(mock_request, mock_call_next)

        assert response.status_code == 200
        mock_rate_limit_service.assert_called_once_with("127.0.0.1", None)

    @pytest.mark.asyncio
    async def test_rate_limit_exceeded(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test request exceeding rate limit returns 429."""
        mock_rate_limit_service.return_value = (False, "Rate limit exceeded")

        response = await rate_limit_middleware(mock_request, mock_call_next)

        assert isinstance(response, JSONResponse)
        assert response.status_code == 429
        assert response.body_dict["code"] == "E007"

    @pytest.mark.asyncio
    async def test_with_key_id(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test rate limit check includes key ID."""
        key_id = "eph_test_key"
        mock_request.headers["X-Ephemeral-Key"] = key_id
        mock_rate_limit_service.return_value = (True, None)

        response = await rate_limit_middleware(mock_request, mock_call_next)

        assert response.status_code == 200
        mock_rate_limit_service.assert_called_once_with("127.0.0.1", key_id)

    @pytest.mark.asyncio
    async def test_disabled_rate_limiting(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test that requests pass when rate limiting disabled."""
        with patch("middleware.rate_limit_middleware.config.RATE_LIMIT_ENABLED", False):
            response = await rate_limit_middleware(mock_request, mock_call_next)
            assert response.status_code == 200
            mock_rate_limit_service.assert_not_called()

    @pytest.mark.asyncio
    async def test_proxy_header(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test IP extraction from X-Forwarded-For header."""
        mock_request.client.host = None
        mock_request.headers["X-Forwarded-For"] = "10.0.0.1, 10.0.0.2"
        mock_rate_limit_service.return_value = (True, None)

        response = await rate_limit_middleware(mock_request, mock_call_next)

        assert response.status_code == 200
        mock_rate_limit_service.assert_called_once_with("10.0.0.1", None)

    @pytest.mark.asyncio
    async def test_service_unavailable(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test service unavailable returns 503."""
        with patch("middleware.rate_limit_middleware.ServiceUnavailableError") as MockError:
            mock_rate_limit_service.side_effect = Exception("REDIS_DOWN")
            response = await rate_limit_middleware(mock_request, mock_call_next)
            assert isinstance(response, JSONResponse)
            assert response.status_code == 503

    @pytest.mark.asyncio
    async def test_fail_open_on_error(self, mock_request, mock_call_next, mock_rate_limit_service):
        """Test middleware fails open on unexpected error."""
        mock_rate_limit_service.side_effect = RuntimeError("Unexpected error")

        response = await rate_limit_middleware(mock_request, mock_call_next)

        # Should not block on error - fail open
        assert response.status_code == 200
