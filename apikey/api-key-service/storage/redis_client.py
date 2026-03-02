"""Redis client wrapper with connection pooling and pipeline support."""
import redis.asyncio as redis
from redis.asyncio import ConnectionPool
from typing import Optional, Dict, Any, List
import logging
from redis import ResponseError

from config.config import config

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client wrapper with connection pooling."""

    def __init__(self):
        """Initialize Redis client with connection pool."""
        self._pool: Optional[ConnectionPool] = None
        self._client: Optional[redis.Redis] = None

    async def connect(self) -> None:
        """Establish connection to Redis."""
        try:
            self._pool = ConnectionPool(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                db=config.REDIS_DB,
                password=config.REDIS_PASSWORD if config.REDIS_PASSWORD else None,
                max_connections=config.REDIS_POOL_SIZE,
                decode_responses=True,
                socket_timeout=config.REDIS_TIMEOUT,
            )
            self._client = redis.Redis(connection_pool=self._pool)
            await self._client.ping()
            logger.info("Redis client connected successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.close()
            logger.info("Redis client disconnected")

    async def ping(self) -> bool:
        """Check Redis connection health."""
        try:
            if self._client:
                await self._client.ping()
                return True
            return False
        except Exception as e:
            logger.error(f"Redis ping failed: {e}")
            return False

    async def get(self, key: str) -> Optional[str]:
        """Get value by key."""
        try:
            return await self._client.get(key)
        except Exception as e:
            logger.error(f"Redis GET failed for key {key}: {e}")
            raise

    async def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        """Set key-value pair with optional expiration."""
        try:
            return await self._client.set(key, value, ex=ex)
        except Exception as e:
            logger.error(f"Redis SET failed for key {key}: {e}")
            raise

    async def hget(self, name: str, key: str) -> Optional[str]:
        """Get hash field value."""
        try:
            return await self._client.hget(name, key)
        except Exception as e:
            logger.error(f"Redis HGET failed for {name}:{key}: {e}")
            raise

    async def hgetall(self, name: str) -> Dict[str, str]:
        """Get all hash fields and values."""
        try:
            return await self._client.hgetall(name)
        except Exception as e:
            logger.error(f"Redis HGETALL failed for {name}: {e}")
            raise

    async def hset(self, name: str, mapping: Dict[str, Any]) -> int:
        """Set multiple hash fields."""
        try:
            return await self._client.hset(name, mapping=mapping)
        except Exception as e:
            logger.error(f"Redis HSET failed for {name}: {e}")
            raise

    async def hdel(self, name: str, *keys: str) -> int:
        """Delete hash fields."""
        try:
            return await self._client.hdel(name, *keys)
        except Exception as e:
            logger.error(f"Redis HDEL failed for {name}: {e}")
            raise

    async def incr(self, key: str) -> int:
        """Increment key value by 1."""
        try:
            return await self._client.incr(key)
        except Exception as e:
            logger.error(f"Redis INCR failed for key {key}: {e}")
            raise

    async def decr(self, key: str) -> int:
        """Decrement key value by 1."""
        try:
            return await self._client.decr(key)
        except Exception as e:
            logger.error(f"Redis DECR failed for key {key}: {e}")
            raise

    async def setex(self, key: str, time: int, value: str) -> bool:
        """Set key with expiration time."""
        try:
            return await self._client.setex(key, time, value)
        except Exception as e:
            logger.error(f"Redis SETEX failed for key {key}: {e}")
            raise

    async def expire(self, key: str, time: int) -> bool:
        """Set expiration time for existing key."""
        try:
            return await self._client.expire(key, time)
        except Exception as e:
            logger.error(f"Redis EXPIRE failed for key {key}: {e}")
            raise

    async def ttl(self, key: str) -> int:
        """Get time to live for key in seconds."""
        try:
            return await self._client.ttl(key)
        except Exception as e:
            logger.error(f"Redis TTL failed for key {key}: {e}")
            raise

    async def delete(self, *keys: str) -> int:
        """Delete one or more keys."""
        try:
            return await self._client.delete(*keys)
        except Exception as e:
            logger.error(f"Redis DELETE failed for keys {keys}: {e}")
            raise

    async def exists(self, *keys: str) -> int:
        """Check if keys exist."""
        try:
            return await self._client.exists(*keys)
        except Exception as e:
            logger.error(f"Redis EXISTS failed for keys {keys}: {e}")
            raise

    async def sadd(self, name: str, *values: Any) -> int:
        """Add members to set."""
        try:
            return await self._client.sadd(name, *values)
        except Exception as e:
            logger.error(f"Redis SADD failed for {name}: {e}")
            raise

    async def smembers(self, name: str) -> set:
        """Get all set members."""
        try:
            return await self._client.smembers(name)
        except Exception as e:
            logger.error(f"Redis SMEMBERS failed for {name}: {e}")
            raise

    async def sismember(self, name: str, value: Any) -> bool:
        """Check if value is in set."""
        try:
            return await self._client.sismember(name, value)
        except Exception as e:
            logger.error(f"Redis SISMEMBER failed for {name}: {e}")
            raise

    async def scan(self, match: str = "*", count: int = 10) -> List[str]:
        """Scan keys matching pattern."""
        try:
            keys = []
            async for key in self._client.scan_iter(match=match, count=count):
                keys.append(key)
            return keys
        except Exception as e:
            logger.error(f"Redis SCAN failed for pattern {match}: {e}")
            raise

    def pipeline(self) -> redis.client.Pipeline:
        """Create Redis pipeline for atomic operations."""
        try:
            if self._client is None:
                raise RuntimeError("Redis client not initialized")
            return self._client.pipeline()
        except Exception as e:
            logger.error(f"Failed to create Redis pipeline: {e}")
            raise


# Singleton instance
redis_client = RedisClient()
