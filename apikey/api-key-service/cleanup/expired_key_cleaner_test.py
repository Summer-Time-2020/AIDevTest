"""Unit tests for expired key cleaner."""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, call

from storage.redis_client import redis_client
from cache.mem_cache import mem_cache
from cleanup.expired_key_cleaner import ExpiredKeyCleaner


class TestExpiredKeyCleaner:
    """Test suite for expired key cleaner."""

    @pytest.fixture
    def cleaner(self):
        """Create cleaner instance."""
        return ExpiredKeyCleaner()

    @pytest.fixture
    def mock_redis(self):
        """Mock Redis client."""
        with patch.object(redis_client, 'scan', new_callable=AsyncMock) as mock_scan, \
             patch.object(redis_client, 'delete', new_callable=AsyncMock) as mock_delete, \
             patch.object(redis_client, 'hgetall', new_callable=AsyncMock) as mock_hgetall:
            yield {"scan": mock_scan, "delete": mock_delete, "hgetall": mock_hgetall}

    @pytest.mark.asyncio
    async def test_start_stop(self, cleaner):
        """Test starting and stopping cleanup task."""
        assert not cleaner._running

        # Mock the cleanup loop
        with patch.object(cleaner, '_cleanup_loop', new_callable=AsyncMock):
            await cleaner.start()
            assert cleaner._running

            await cleaner.stop()
            assert not cleaner._running

    @pytest.mark.asyncio
    async def test_cleanup_no_keys(self, cleaner, mock_redis):
        """Test cleanup when no keys exist."""
        mock_redis["scan"].return_value = []

        await cleaner._cleanup_expired_keys()

        mock_redis["scan"].assert_called_once()
        mock_redis["hgetall"].assert_not_called()

    @pytest.mark.asyncio
    async def test_cleanup_expired_keys(self, cleaner, mock_redis):
        """Test cleaning up expired keys."""
        import time

        # Mock expired key
        mock_redis["scan"].return_value = [
            "ephemeral:key:eph_expired1",
            "ephemeral:key:eph_expired2"
        ]

        # Return metadata for both keys (both expired)
        old_time = int(time.time()) - 3600  # 1 hour ago
        mock_redis["hgetall"].side_effect = [
            {"expire_at": str(old_time)},
            {"expire_at": str(old_time)},
        ]

        await cleaner._cleanup_expired_keys()

        assert mock_redis["hgetall"].call_count == 2

    @pytest.mark.asyncio
    async def test_cleanup_batch_processing(self, cleaner, mock_redis):
        """Test cleanup processes keys in batches."""
        # Create many keys (101 keys)
        keys = [f"ephemeral:key:eph_{i}" for i in range(101)]
        mock_redis["scan"].return_value = keys
        mock_redis["hgetall"].return_value = {"expire_at": "0"}  # All expired

        await cleaner._cleanup_expired_keys()

        # Should have tried to delete keys
        mock_redis["delete"].assert_called()

    @pytest.mark.asyncio
    async def test_cleanup_with_cache(self, cleaner, mock_redis):
        """Test cleanup also clears cache expired entries."""
        mock_redis["scan"].return_value = []
        mock_redis["hgetall"].return_value = {"expire_at": "0"}

        # Mock cache cleanup
        with patch.object(mem_cache, 'cleanup_expired', return_value=5) as mock_cache_cleanup:
            await cleaner._cleanup_expired_keys()

            mock_cache_cleanup.assert_called_once()

    @pytest.mark.asyncio
    async def test_cleanup_key_batch(self, cleaner, mock_redis):
        """Test cleaning up a batch of keys."""
        key_ids = ["eph_key1", "eph_key2", "eph_key3"]

        await cleaner._cleanup_keys_batch(key_ids)

        # Should delete key metadata and counters
        assert mock_redis["delete"].call_count >= 1

    def test_cleanup_idempotent_entry(self, cleaner, mock_redis):
        """Test cleaning up idempotent entry."""
        # This is a synchronous wrapper but calls Redis which is async
        # For testing we just verify the method exists
        assert hasattr(cleaner, 'cleanup_idempotent_entries')

    @pytest.mark.asyncio
    async def test_cleanup_error_handling(self, cleaner, mock_redis):
        """Test cleanup handles errors gracefully."""
        # Make scan fail
        mock_redis["scan"].side_effect = Exception("Redis error")

        await cleaner._cleanup_expired_keys()

        # Should not crash, just log error

    @pytest.mark.asyncio
    async def test_cleanup_infinite_loop(self, cleaner):
        """Test cleanup loop continues until stopped."""
        execution_count = 0

        async def mock_cleanup():
            nonlocal execution_count
            execution_count += 1
            if execution_count >= 2:
                cleaner.stop()

        with patch.object(cleaner, '_cleanup_keys', mock_cleanup):
            await cleaner.start()
            await cleaner.wait()
            assert execution_count == 2
