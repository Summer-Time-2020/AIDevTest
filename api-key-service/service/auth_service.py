"""Authentication service for ephemeral key validation."""
import time
import logging
from typing import Optional

from config.config import config
from storage.redis_client import redis_client
from cache.mem_cache import mem_cache
from models.key_models import KeyInfo, EphemeralKeyInvalidError, ServiceUnavailableError


logger = logging.getLogger(__name__)


class AuthService:
    """Service for authenticating ephemeral keys."""

    async def validate_key(self, key_id: str) -> KeyInfo:
        """
        Validate ephemeral key with 3-step verification.

        Args:
            key_id: Key ID to validate.

        Returns:
            KeyInfo if valid.

        Raises:
            EphemeralKeyInvalidError: If key is invalid (not found/expired/exhausted).
        """
        try:
            # Step 1: Get key info (try cache first)
            key_info = await self._get_key_info(key_id)

            # Step 2: Existence check
            if key_info is None:
                logger.warning(f"Key not found: {key_id}")
                raise EphemeralKeyInvalidError()

            current_time = int(time.time())

            # Step 3: Expiration check
            if key_info.expire_at < current_time:
                logger.warning(f"Key expired: {key_id}, expired_at={key_info.expire_at}")
                # Update cache status
                if config.CACHE_ENABLED and mem_cache.get(key_id):
                    key_info.status = "expired"
                    mem_cache.set(key_id, key_info)
                raise EphemeralKeyInvalidError()

            # Step 4: Exhausted check (remaining count)
            if key_info.remaining <= 0:
                logger.warning(f"Key exhausted: {key_id}")
                # Update cache status
                if config.CACHE_ENABLED and mem_cache.get(key_id):
                    key_info.status = "exhausted"
                    mem_cache.set(key_id, key_info)
                raise EphemeralKeyInvalidError()

            logger.debug(f"Key validated successfully: {key_id}")
            return key_info

        except EphemeralKeyInvalidError:
            raise
        except Exception as e:
            logger.error(f"Error validating key {key_id}: {e}")
            raise ServiceUnavailableError()

    async def decrement_remaining(self, key_id: str, key_info: KeyInfo) -> int:
        """
        Atomically decrement remaining request count.

        Args:
            key_id: Key ID to decrement.
            key_info: Current key info.

        Returns:
            New remaining count.

        Raises:
            ServiceUnavailableError: If Redis operation fails.
        """
        try:
            # Atomic decrement using Redis DECR
            new_remaining = await redis_client.decr(f"ephemeral:count:{key_id}")

            # Update cache if enabled
            if config.CACHE_ENABLED:
                key_info.remaining = new_remaining
                mem_cache.set(key_id, key_info)

            logger.debug(f"Decremented key {key_id}, remaining: {new_remaining}")

            return new_remaining

        except Exception as e:
            logger.error(f"Error decrementing key {key_id}: {e}")
            raise ServiceUnavailableError()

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


# Singleton instance
auth_service = AuthService()
