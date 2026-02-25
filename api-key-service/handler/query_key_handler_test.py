"""Unit tests for query key handler."""
import pytest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from models.key_models import QueryKeyResponse
from service.key_service import key_service
from handler.query_key_handler import query_key


@pytest.fixture
def mock_key_service():
    """Mock key service."""
    with patch.object(key_service, 'query_key', new_callable=AsyncMock) as mock:
        yield mock


class TestQueryKeyHandler:
    """Test suite for query key handler."""

    @pytest.mark.asyncio
    async def test_query_key_success(self, mock_key_service):
        """Test successful key query."""
        key_id = "eph_a1b2c3d4"
        expected_response = QueryKeyResponse(
            key_id=key_id,
            expire_at=1709251800,
            max_requests=100,
            remaining=50,
            status="active"
        )
        mock_key_service.return_value = expected_response

        result = await query_key(key_id)

        assert result == expected_response
        mock_key_service.assert_called_once_with(key_id)

    @pytest.mark.asyncio
    async def test_query_key_not_found(self, mock_key_service):
        """Test query key not found raises 404."""
        key_id = "eph_nonexistent"
        mock_key_service.side_effect = Exception("KEY_NOT_FOUND")

        with patch("handler.query_key_handler.KeyNotFoundError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await query_key(key_id)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 404

    @pytest.mark.asyncio
    async def test_query_key_service_unavailable(self, mock_key_service):
        """Test query key when Redis is unavailable raises 503."""
        key_id = "eph_a1b2c3d4"
        mock_key_service.side_effect = Exception("REDIS_ERROR")

        with patch("handler.query_key_handler.ServiceUnavailableError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await query_key(key_id)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 503

    @pytest.mark.asyncio
    async def test_query_key_internal_error(self, mock_key_service):
        """Test query key with internal error raises 500."""
        key_id = "eph_a1b2c3d4"
        mock_key_service.side_effect = Exception("Database error")

        with patch("handler.query_key_handler.InternalError") as MockError:
            MockError.side_effect = Exception("test")
            try:
                await query_key(key_id)
                assert False, "Should have raised HTTPException"
            except HTTPException as e:
                assert e.status_code == 500
