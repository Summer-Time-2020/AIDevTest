"""Expired key cleanup service."""
import asyncio
import time
import logging
from typing import List, Optional

from config.config import config
from storage.redis_client import redis_client
from cache.mem_cache import mem_cache
from service.key_service import key_service
from models.key_models import KeyInfo


logger = logging.getLogger(__name__)


class ExpiredKeyCleaner:
    """Service for cleaning up expired ephemeral keys."""

    def __init__(self):
        """Initialize expired key cleaner."""
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the periodic cleanup task."""
        if self._running:
            logger.warning("Cleanup task already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._cleanup_loop())
        logger.info(f"Started expired key cleanup task (interval: {config.CLEANUP_INTERVAL}s)")

    async def stop(self) -> None:
        """Stop the periodic cleanup task."""
        if not self._running:
            return

        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        logger.info("Stopped expired key cleanup task")

    async def _cleanup_loop(self) -> None:
        """Main cleanup loop that runs periodically."""
        while self._running:
            try:
                await self._cleanup_expired_keys()
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")

            # Wait for next interval
            await asyncio.sleep(config.CLEANUP_INTERVAL)

    async def _cleanup_expired_keys(self) -> None:
        """Perform one iteration of expired key cleanup."""
        try:
            logger.debug("Starting expired keys cleanup")

            # Get all ephemeral key keys from Redis
            keys = await redis_client.scan(match="ephemeral:key:*", count=config.CLEANUP_BATCH_SIZE)

            if not keys:
                logger.debug("No ephemeral keys to check")
                return

            expired_keys = []
            current_time = int(asyncio.get_event_loop().time())

            # Check each key for expiration
            for redis_key in keys:
                try:
                    # Extract key_id from redis_key (ephemeral:key:{key_id})
                    key_id = redis_key.split(":")[-1]

                    # Get key metadata
                    key_data = await redis_client.hgetall(redis_key)

                    if not key_data:
                        # Key exists but no metadata - should be cleaned up
                        expired_keys.append(key_id)
                        continue

                    # Check if expired
                    expire_at = int(key_data.get("expire_at", 0))
                    now = int(time.time())

                    if expire_at < now:
                        expired_keys.append(key_id)
                        logger.debug(f"Found expired key: {key_id}")

                except Exception as e:
                    logger.warning(f"Error checking key {redis_key}: {e}")
                    continue

            # Cleanup expired keys in batches
            if expired_keys:
                await self._cleanup_keys_batch(expired_keys)
                logger.info(f"Cleaned up {len(expired_keys)} expired keys")
            else:
                logger.debug("No expired keys found")

            # Also cleanup cache expired entries
            if config.CACHE_ENABLED:
                cache_cleaned = mem_cache.cleanup_expired()
                if cache_cleaned > 0:
                    logger.info(f"Cleaned up {cache_cleaned} expired cache entries")

        except Exception as e:
            logger.error(f"Error during expired keys cleanup: {e}")
            raise

    async def _cleanup_keys_batch(self, key_ids: List[str]) -> None:
        """
        Cleanup a batch of expired keys.

        Args:
            key_ids: List of key IDs to cleanup.
        """
        batch_count = len(key_ids)

        # Process keys in smaller batches to avoid Redis overload
        batch_size = 50

        for i in range(0, batch_count, batch_size):
            batch = key_ids[i:i + batch_size]

            # Build delete list for this batch
            keys_to_delete = []
            idempotent_keys = []

            for key_id in batch:
                keys_to_delete.extend([
                    f"ephemeral:key:{key_id}",
                    f"ephemeral:count:{key_id}"
                ])

                # Note: idempotent keys use params hash, we'd need to reverse lookup
                # For now, we skip idempotent cleanup

            # Delete keys from Redis
            if keys_to_delete:
                try:
                    deleted_count = await redis_client.delete(*keys_to_delete)
                    logger.debug(f"Deleted {deleted_count} Redis keys")
                except Exception as e:
                    logger.error(f"Error deleting Redis keys: {e}")

            # Delete from cache
            if config.CACHE_ENABLED:
                for key_id in batch:
                    mem_cache.delete(key_id)

            # Small delay between batches
            if i + batch_size < batch_count:
                await asyncio.sleep(0.1)

    async def cleanup_idempotent_entries(self, params_hash: str, key_id: str) -> None:
        """
        Cleanup idempotency entry for a specific params hash.

        Args:
            params_hash: Hash of creation parameters.
            key_id: Key ID that was using this params hash.
        """
        try:
            await redis_client.delete(f"ephemeral:idempotent:{params_hash}")
            logger.debug(f"Cleaned up idempotent entry: {params_hash}")
        except Exception as e:
            logger.warning(f"Error cleaning up idempotent entry {params_hash}: {e}")


# Singleton instance
expired_key_cleaner = ExpiredKeyCleaner()
