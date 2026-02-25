"""Key service for creating and querying ephemeral keys."""
import hashlib
import uuid
import time
import logging
from typing import Optional

from config.config import config
from storage.redis_client import redis_client
from cache.mem_cache import mem_cache
from models.key_models import (
    KeyInfo, CreateKeyRequest, CreateKeyResponse, QueryKeyResponse,
    InvalidTTLError, InvalidMaxRequestsError, KeyNotFoundError,
    InternalError, ServiceUnavailableError
)


logger = logging.getLogger(__name__)


class KeyService:
    """Service for managing ephemeral keys."""

    async def create_key(self, request: CreateKeyRequest) -> CreateKeyResponse:
        """
        Create a new ephemeral key or return existing one if idempotent.

        Args:
            request: Key creation request with TTL and max_requests.

        Returns:
            CreateKeyResponse with key, expire_at, and remaining.

        Raises:
            APIError: If validation fails or Redis operation fails.
        """
        try:
            # Validate input
            if request.ttl_seconds < 0 or request.ttl_seconds > config.KEY_TTL_MAX:
                raise InvalidTTLError()

            if request.max_requests < 1 or request.max_requests > config.KEY_MAX_REQUESTS_MAX:
                raise InvalidMaxRequestsError()

            # Calculate parameters hash for idempotency
            params_hash = self._calculate_params_hash(request.ttl_seconds, request.max_requests)

            # Check idempotency
            existing_key = await self._check_idempotency(params_hash)
            if existing_key:
                logger.info(f"Returning existing key for idempotent request")
                return existing_key

            # Generate new key
            key_id = f"{config.KEY_PREFIX}{uuid.uuid4().hex}"
            current_time = int(time.time())
            expire_at = current_time + request.ttl_seconds

            # Build key info
            key_info = KeyInfo(
                key=key_id,
                key_id=key_id,
                max_requests=request.max_requests,
                remaining=request.max_requests,
                expire_at=expire_at,
                status="active",
                created_at=current_time
            )

            # Store in Redis using pipeline for atomicity
            await self._store_key_atomic(key_info)

            # Cache the key info
            if config.CACHE_ENABLED:
                mem_cache.set(key_id, key_info)

            # Record idempotency
            await self._record_idempotency(params_hash, key_id, expire_at)

            logger.info(f"Created ephemeral key: {key_id}, expires at: {expire_at}")

            return CreateKeyResponse(
                key=key_info.key,
                expire_at=key_info.expire_at,
                remaining=key_info.remaining
            )

        except APIError:
            raise
        except Exception as e:
            logger.error(f"Failed to create key: {e}")
            raise InternalError(str(e))

    async def query_key(self, key_id: str) -> QueryKeyResponse:
        """
        Query ephemeral key information.

        Args:
            key_id: Key ID to query.

        Returns:
            QueryKeyResponse with key information.

        Raises:
            APIError: If key not found or Redis operation fails.
        """
        try:
            # Try cache first
            key_info = await self._get_key_info(key_id)

            if key_info is None:
                raise KeyNotFoundError()

            current_time = int(time.time())
            status = self._determine_status(key_info, current_time)

            # Get remaining from counter
            remaining_str = await redis_client.get(f"ephemeral:count:{key_id}")
            remaining = int(remaining_str) if remaining_str else 0

            return QueryKeyResponse(
                key_id=key_info.key_id,
                expire_at=key_info.expire_at,
                max_requests=key_info.max_requests,
                remaining=remaining,
                status=status
            )

        except APIError:
            raise
        except Exception as e:
            logger.error(f"Failed to query key {key_id}: {e}")
            raise InternalError(str(e))

    async def _get_key_info(self, key_id: str) -> Optional[KeyInfo]:
        """
        Get key info, trying cache first then Redis.

        Args:
            key_id: Key ID to get info for.

        Returns:
            KeyInfo if found, None otherwise.
        """
        # Try cache first
        if config.CACHE_ENABLED:
            cached = mem_cache.get(key_id)
            if cached:
                return cached

        # Fallback to Redis
        key_data = await redis_client.hgetall(f"ephemeral:key:{key_id}")
        if not key_data:
            return None

        key_info = KeyInfo(
            key=key_data.get("key", ""),
            key_id=key_data.get("key_id", ""),
            max_requests=int(key_data.get("max_requests", 0)),
            remaining=int(key_data.get("remaining", 0)),
            expire_at=int(key_data.get("expire_at", 0)),
            status=key_data.get("status", "active"),
            created_at=int(key_data.get("created_at", 0))
        )

        # Update cache
        if config.CACHE_ENABLED:
            mem_cache.set(key_id, key_info)

        return key_info

    def _calculate_params_hash(self, ttl_seconds: int, max_requests: int) -> str:
        """Calculate hash of parameters for idempotency."""
        params_str = f"{ttl_seconds}:{max_requests}"
        return hashlib.sha256(params_str.encode()).hexdigest()

    async def _check_idempotency(self, params_hash: str) -> Optional[CreateKeyResponse]:
        """
        Check if a key with same parameters already exists.

        Args:
            params_hash: Hash of creation parameters.

        Returns:
            CreateKeyResponse if exists, None otherwise.
        """
        existing_key_id = await redis_client.hget(f"ephemeral:idempotent:{params_hash}", "key_id")

        if existing_key_id:
            # Get key info
            key_info = await self._get_key_info(existing_key_id)
            if key_info:
                current_time = int(time.time())
                if key_info.expire_at >= current_time:
                    return CreateKeyResponse(
                        key=key_info.key,
                        expire_at=key_info.expire_at,
                        remaining=key_info.remaining
                    )

        return None

    async def _store_key_atomic(self, key_info: KeyInfo) -> None:
        """
        Store key info, counter, and set TTL atomically using pipeline.

        Args:
            key_info: Key information to store.
        """
        pipeline = redis_client.pipeline()

        # Store key metadata
        pipeline.hset(f"ephemeral:key:{key_info.key_id}", mapping={
            "key": key_info.key,
            "key_id": key_info.key_id,
            "max_requests": key_info.max_requests,
            "remaining": key_info.remaining,
            "status": key_info.status,
            "created_at": key_info.created_at,
            "expire_at": key_info.expire_at
        })

        # Set TTL on key metadata
        ttl_seconds = key_info.expire_at - int(time.time())
        pipeline.expire(f"ephemeral:key:{key_info.key_id}", ttl_seconds)

        # Initialize counter
        pipeline.set(f"ephemeral:count:{key_info.key_id}", key_info.remaining)

        # Execute atomically
        results = await pipeline.execute()

        if not all(results):
            raise ServiceUnavailableError()

    async def _record_idempotency(self, params_hash: str, key_id: str, expire_at: int) -> None:
        """
        Record idempotency mapping.

        Args:
            params_hash: Hash of creation parameters.
            key_id: Key ID created.
            expire_at: Expiration timestamp.
        """
        ttl_seconds = expire_at - int(time.time())
        pipeline = redis_client.pipeline()

        pipeline.hset(f"ephemeral:idempotent:{params_hash}", "key_id", key_id)
        pipeline.expire(f"ephemeral:idempotent:{params_hash}", ttl_seconds)

        await pipeline.execute()

    def _determine_status(self, key_info: KeyInfo, current_time: int) -> str:
        """
        Determine key status based on expiration and remaining counts.

        Args:
            key_info: Key information.
            current_time: Current timestamp.

        Returns:
            Status string: active/expired/exhausted.
        """
        if key_info.expire_at < current_time:
            return "expired"
        elif key_info.remaining <= 0:
            return "exhausted"
        return "active"

    async def cleanup_expired_key(self, key_id: str) -> None:
        """
        Cleanup an expired key from Redis and cache.

        Args:
            key_id: Key ID to cleanup.
        """
        try:
            # Delete from Redis
            await redis_client.delete(
                f"ephemeral:key:{key_id}",
                f"ephemeral:count:{key_id}"
            )

            # Delete from cache
            if config.CACHE_ENABLED:
                mem_cache.delete(key_id)

            logger.debug(f"Cleaned up expired key: {key_id}")

        except Exception as e:
            logger.warning(f"Failed to cleanup key {key_id}: {e}")


# Singleton instance
key_service = KeyService()
