"""Unit tests for create key handler."""
import pytest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from models.key_models import CreateKeyRequest, CreateKeyResponse
from service.key_service import key_service
from handler.create_key_handler import create_key


@pytest.fixture
def mock_key_service():
    """Mock key service."""
    with patch.object(key_service, 'create_key', new_callable=AsyncMock) as mock:
        yield mock


class TestCreateKeyHandler:
    """Test suite for create key handler."""

    @pytest.mark.asyncio
    async def test_create_key_success(self, mock_key_service):
        """Test successful key creation."""
        request = CreateKeyRequest(ttl_seconds=600, max_requests=100)
        expected_response = CreateKeyResponse(
            key="eph_a1b2c3d4",
            expire_at=1709251800,
            remaining=100
        )
        mock_key_service.return_value = expected_response

        result = await create_key(request)

        assert result == expected_response
        mock_key_service.assert_called_once_with(request)

    @pytest.mark.asyncio
    async def test_create_key_invalid_ttl(self, mock_key_service):
        """Test create key with invalid TTL raises 400."""
        request = CreateKeyRequest(ttl_seconds=-1, max_requests=100)
        mock_key_service.side_effect = Exception("INVALID_TTL")

        with patch("handler.create_key_handler.InvalidTTLError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await create_key(request)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 400

    @pytest.mark.asyncio
    async def test_create_key_invalid_max_requests(self, mock_key_service):
        """Test create key with invalid max_requests raises 400."""
        request = CreateKeyRequest(ttl_seconds=600, max_requests=0)
        mock_key_service.side_effect = Exception("INVALID_MAX_REQUESTS")

        with patch("handler.create_key_handler.InvalidMaxRequestsError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await create_key(request)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 400

    @pytest.mark.asyncio
    async def test_create_key_service_unavailable(self, mock_key_service):
        """Test create key when Redis is unavailable raises 503."""
        request = CreateKeyRequest(ttl_seconds=600, max_requests=100)

        with patch("handler.create_key_handler.ServiceUnavailableError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await create_key(request)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 503

    @pytest.mark.asyncio
    async def test_create_key_internal_error(self, mock_key_service):
        """Test create key with internal error raises 500."""
        request = CreateKeyRequest(ttl_seconds=600, max_requests=100)
        mock_key_service.side_effect = Exception("Database error")

        with patch("handler.create_key_handler.InternalError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await create_key(request)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 500
