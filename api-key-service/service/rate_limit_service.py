"""Rate limiting service using token bucket algorithm."""
import logging
from typing import Optional
from collections import defaultdict
import time
import threading

from config.config import config
from storage.redis_client import redis_client
from models.key_models import ServiceUnavailableError


logger = logging.getLogger(__name__)


class TokenBucket:
    """Token bucket implementation for rate limiting."""

    def __init__(self, capacity: int, refill_rate: int):
        """
        Initialize token bucket.

        Args:
            capacity: Maximum number of tokens.
            refill_rate: Tokens to add per second.
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.time()
        self._lock = threading.Lock()

    def consume(self, tokens: int = 1) -> bool:
        """
        Try to consume tokens from bucket.

        Args:
            tokens: Number of tokens to consume.

        Returns:
            True if tokens consumed successfully, False otherwise.
        """
        with self._lock:
            now = time.time()
            elapsed = now - self.last_refill

            # Refill tokens
            self.tokens = min(
                self.capacity,
                self.tokens + elapsed * self.refill_rate
            )
            self.last_refill = now

            # Check if enough tokens available
            if self.tokens >= tokens:
                self.tokens -= tokens
                return True

            return False

    def reset(self) -> None:
        """Reset bucket to full capacity."""
        with self._lock:
            self.tokens = self.capacity
            self.last_refill = time.time()


class RedisTokenBucket:
    """Distributed token bucket using Redis for rate limiting."""

    def __init__(self, redis_client):
        """
        Initialize Redis token bucket.

        Args:
            redis_client: Redis client instance.
        """
        self.redis = redis_client

    async def consume(self, key: str, capacity: int, refill_rate: int,
                      tokens: int = 1, window: int = 60) -> bool:
        """
        Try to consume tokens from distributed bucket.

        Args:
            key: Unique key for this rate limit (e.g., ip address).
            capacity: Maximum number of tokens.
            refill_rate: Tokens to add per second (or per window).
            tokens: Number of tokens to consume.
            window: Time window in seconds for refill calculation.

        Returns:
            True if tokens consumed successfully, False otherwise.
        """
        try:
            # Simplified approach: use INCR with EXPIRE (sliding window)
            # This is simpler but less accurate than token bucket
            result = await self._simple_rate_limit(key, capacity, window)
            return result

        except Exception as e:
            logger.error(f"Redis rate limit error for key {key}: {e}")
            raise ServiceUnavailableError()

    async def _simple_rate_limit(self, key: str, limit: int, window: int) -> bool:
        """
        Simple rate limit using sliding window counter.

        Args:
            key: Rate limit key.
            limit: Maximum requests allowed.
            window: Time window in seconds.

        Returns:
            True if under limit, False otherwise.
        """
        try:
            pipeline = self.redis.pipeline()

            # INCR and EXPIRE in pipeline (not atomic but close enough)
            current = await self.redis.incr(key)

            # Set expiry if first request
            if current == 1:
                await self.redis.expire(key, window)

            if current > limit:
                return False

            return True

        except Exception as e:
            logger.error(f"Simple rate limit error: {e}")
            raise ServiceUnavailableError()


class RateLimitService:
    """Service for rate limiting based on IP and Key."""

    def __init__(self):
        """Initialize rate limiting service."""
        # In-memory buckets for local rate limiting
        self._ip_buckets = defaultdict(lambda: TokenBucket(
            config.RATE_LIMIT_PER_IP, config.RATE_LIMIT_PER_IP
        ))
        self._key_buckets = defaultdict(lambda: TokenBucket(
            config.RATE_LIMIT_PER_KEY, config.RATE_LIMIT_PER_KEY
        ))
        self.redis_bucket = RedisTokenBucket(redis_client)

    async def check_rate_limit(
        self,
        ip_address: str,
        key_id: Optional[str] = None
    ) -> tuple[bool, Optional[str]]:
        """
        Check if request is within rate limits.

        Args:
            ip_address: Client IP address.
            key_id: Optional key ID for key-based rate limiting.

        Returns:
            Tuple of (allowed, reason) where allowed is True if request allowed.
        """
        if not config.RATE_LIMIT_ENABLED:
            return True, None

        # Check IP-based rate limit
        ip_key = f"rate_limit:ip:{ip_address}"
        if not await self._check_ip_limit(ip_key):
            logger.warning(f"IP rate limit exceeded: {ip_address}")
            return False, f"IP rate limit exceeded: {config.RATE_LIMIT_PER_IP} requests/{config.RATE_LIMIT_WINDOW}s"

        # Check key-based rate limit if key_id provided
        if key_id:
            key_key = f"rate_limit:key:{key_id}"
            if not await self._check_key_limit(key_key):
                logger.warning(f"Key rate limit exceeded: {key_id}")
                return False, f"Key rate limit exceeded: {config.RATE_LIMIT_PER_KEY} requests/{config.RATE_LIMIT_WINDOW}s"

        return True, None

    async def _check_ip_limit(self, ip_key: str) -> bool:
        """Check IP rate limit."""
        if config.RATE_LIMIT_ALGORITHM == "token_bucket":
            return await self.redis_bucket.consume(
                ip_key,
                config.RATE_LIMIT_PER_IP,
                config.RATE_LIMIT_PER_IP,
                1,
                config.RATE_LIMIT_WINDOW
            )
        return True

    async def _check_key_limit(self, key_key: str) -> bool:
        """Check key rate limit."""
        if config.RATE_LIMIT_ALGORITHM == "token_bucket":
            return await self.redis_bucket.consume(
                key_key,
                config.RATE_LIMIT_PER_KEY,
                config.RATE_LIMIT_PER_KEY,
                1,
                config.RATE_LIMIT_WINDOW
            )
        return True

    def cleanup_old_limits(self, ttl_seconds: int = 86400) -> None:
        """
        Cleanup old rate limit entries from memory.

        Args:
            ttl_seconds: Age in seconds after which entries are cleaned up.
        """
        # Redis-based limits auto-expire, this is for local buckets
        # Remove buckets not used recently
        to_remove = []
        now = time.time()

        for key, bucket in self._ip_buckets.items():
            if now - bucket.last_refill > ttl_seconds:
                to_remove.append(key)

        for key in to_remove:
            del self._ip_buckets[key]

        if to_remove:
            logger.debug(f"Cleaned up {len(to_remove)} old IP rate limit buckets")


# Singleton instance
rate_limit_service = RateLimitService()
