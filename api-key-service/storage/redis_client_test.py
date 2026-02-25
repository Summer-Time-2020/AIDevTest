"""Unit tests for Redis client."""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from storage.redis_client import RedisClient
import redis.asyncio as redis


@pytest.fixture
async def mock_redis_client():
    """Create a mock Redis client for testing."""
    client = RedisClient()
    # Mock the pool and client
    with patch.object(client, '_pool') as mock_pool:
        mock_redis = MagicMock(spec=redis.Redis)
        mock_redis.ping = AsyncMock(return_value=True)
        mock_redis.get = AsyncMock(return_value="value")
        mock_redis.set = AsyncMock(return_value=True)
        mock_redis.hget = AsyncMock(return_value="field_value")
        mock_redis.hgetall = AsyncMock(return_value={"field": "value"})
        mock_redis.hset = AsyncMock(return_value=1)
        mock_redis.hdel = AsyncMock(return_value=1)
        mock_redis.incr = AsyncMock(return_value=2)
        mock_redis.decr = AsyncMock(return_value=0)
        mock_redis.setex = AsyncMock(return_value=True)
        mock_redis.expire = AsyncMock(return_value=True)
        mock_redis.ttl = AsyncMock(return_value=60)
        mock_redis.delete = AsyncMock(return_value=1)
        mock_redis.exists = AsyncMock(return_value=1)
        mock_redis.sadd = AsyncMock(return_value=1)
        mock_redis.smembers = AsyncMock(return_value=set(["member1"]))
        mock_redis.sismember = AsyncMock(return_value=True)
        client._client = mock_redis
        yield client
        await client.disconnect()


class TestRedisClient:
    """Test suite for Redis client."""

    @pytest.mark.asyncio
    async def test_ping(self, mock_redis_client):
        """Test Redis ping."""
        result = await mock_redis_client.ping()
        assert result is True
        mock_redis_client._client.ping.assert_called_once()

    @pytest.mark.asyncio
    async def test_get(self, mock_redis_client):
        """Test GET operation."""
        result = await mock_redis_client.get("test_key")
        assert result == "value"
        mock_redis_client._client.get.assert_called_once_with("test_key")

    @pytest.mark.asyncio
    async def test_set(self, mock_redis_client):
        """Test SET operation."""
        result = await mock_redis_client.set("test_key", "test_value", ex=60)
        assert result is True
        mock_redis_client._client.set.assert_called_once_with("test_key", "test_value", ex=60)

    @pytest.mark.asyncio
    async def test_hget(self, mock_redis_client):
        """Test HGET operation."""
        result = await mock_redis_client.hget("test_hash", "field")
        assert result == "field_value"
        mock_redis_client._client.hget.assert_called_once_with("test_hash", "field")

    @pytest.mark.asyncio
    async def test_hgetall(self, mock_redis_client):
        """Test HGETALL operation."""
        result = await mock_redis_client.hgetall("test_hash")
        assert result == {"field": "value"}
        mock_redis_client._client.hgetall.assert_called_once_with("test_hash")

    @pytest.mark.asyncio
    async def test_hset(self, mock_redis_client):
        """Test HSET operation."""
        result = await mock_redis_client.hset("test_hash", {"field": "value"})
        assert result == 1
        mock_redis_client._client.hset.assert_called_once()

    @pytest.mark.asyncio
    async def test_decr(self, mock_redis_client):
        """Test DECR operation."""
        result = await mock_redis_client.decr("test_counter")
        assert result == 0
        mock_redis_client._client.decr.assert_called_once_with("test_counter")

    @pytest.mark.asyncio
    async def test_delete(self, mock_redis_client):
        """Test DELETE operation."""
        result = await mock_redis_client.delete("key1", "key2")
        assert result == 1
        mock_redis_client._client.delete.assert_called_once_with("key1", "key2")

    @pytest.mark.asyncio
    async def test_exists(self, mock_redis_client):
        """Test EXISTS operation."""
        result = await mock_redis_client.exists("test_key")
        assert result == 1
        mock_redis_client._client.exists.assert_called_once_with("test_key")

    @pytest.mark.asyncio
    async def test_pipeline(self, mock_redis_client):
        """Test pipeline creation."""
        pipeline = mock_redis_client.pipeline()
        assert pipeline is not None

    @pytest.mark.asyncio
    async def test_sadd(self, mock_redis_client):
        """Test SADD operation."""
        result = await mock_redis_client.sadd("test_set", "member1", "member2")
        assert result == 1
        mock_redis_client._client.sadd.assert_called_once_with("test_set", "member1", "member2")

    @pytest.mark.asyncio
    async def test_scan(self, mock_redis_client):
        """Test SCAN operation."""
        mock_redis_client._client.scan_iter = MagicMock()
        mock_redis_client._client.scan_iter.__aiter__ = AsyncMock(return_value=iter(["key1", "key2"]))
        result = await mock_redis_client.scan(match="eph:*", count=10)
        assert len(result) == 2
        assert "key1" in result
