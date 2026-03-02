"""LRU Memory Cache implementation for hot key metadata."""
import time
from collections import OrderedDict
from typing import Optional, Dict, Any
import threading
from config.config import config
import logging

logger = logging.getLogger(__name__)


class CacheEntry:
    """Cache entry with metadata."""

    def __init__(self, key_id: str, data: Any):
        self.key_id = key_id
        self.data = data
        self.created_at = time.time()
        self.expires_at = self.created_at + config.CACHE_TTL

    def is_expired(self) -> bool:
        """Check if cache entry is expired."""
        return time.time() > self.expires_at


class LRUCache:
    """Thread-safe LRU cache with TTL expiration."""

    def __init__(self, max_size: Optional[int] = None, ttl: Optional[int] = None):
        """
        Initialize LRU cache.

        Args:
            max_size: Maximum number of entries. Defaults to config.CACHE_MAX_SIZE.
            ttl: Time to live in seconds. Defaults to config.CACHE_TTL.
        """
        self._max_size = max_size or config.CACHE_MAX_SIZE
        self._ttl = ttl or config.CACHE_TTL
        self._cache: OrderedDict = OrderedDict()
        self._lock = threading.RLock()
        self._hit_count = 0
        self._miss_count = 0

    def get(self, key_id: str) -> Optional[Any]:
        """
        Get value from cache.

        Args:
            key_id: Cache key identifier.

        Returns:
            Cached data if exists and not expired, None otherwise.
        """
        with self._lock:
            entry = self._cache.get(key_id)
            if entry is None:
                self._miss_count += 1
                logger.debug(f"Cache miss for key: {key_id}")
                return None

            if entry.is_expired():
                self._remove_entry(key_id)
                self._miss_count += 1
                logger.debug(f"Cache expired for key: {key_id}")
                return None

            # Move to end (most recently used)
            self._cache.move_to_end(key_id)
            self._hit_count += 1
            logger.debug(f"Cache hit for key: {key_id}")
            return entry.data

    def set(self, key_id: str, data: Any) -> None:
        """
        Set value in cache.

        Args:
            key_id: Cache key identifier.
            data: Data to cache.
        """
        with self._lock:
            # Update existing entry
            if key_id in self._cache:
                entry = CacheEntry(key_id, data)
                self._cache[key_id] = entry
                self._cache.move_to_end(key_id)
                logger.debug(f"Updated cache for key: {key_id}")
                return

            # Evict oldest if at capacity
            if len(self._cache) >= self._max_size:
                oldest_key = next(iter(self._cache))
                self._remove_entry(oldest_key)
                logger.debug(f"Evicted oldest key: {oldest_key}")

            # Add new entry
            entry = CacheEntry(key_id, data)
            self._cache[key_id] = entry
            logger.debug(f"Added to cache: {key_id}")

    def delete(self, key_id: str) -> bool:
        """
        Delete entry from cache.

        Args:
            key_id: Cache key identifier.

        Returns:
            True if entry was deleted, False if not found.
        """
        with self._lock:
            if key_id in self._cache:
                del self._cache[key_id]
                logger.debug(f"Deleted from cache: {key_id}")
                return True
            return False

    def _remove_entry(self, key_id: str) -> None:
        """Remove entry from cache without logging."""
        if key_id in self._cache:
            del self._cache[key_id]

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
            self._hit_count = 0
            self._miss_count = 0
            logger.info("Cache cleared")

    def size(self) -> int:
        """Get current cache size."""
        with self._lock:
            return len(self._cache)

    def hit_rate(self) -> float:
        """
        Calculate cache hit rate.

        Returns:
            Hit rate as a percentage (0-100).
        """
        with self._lock:
            total = self._hit_count + self._miss_count
            if total == 0:
                return 0.0
            return (self._hit_count / total) * 100

    def cleanup_expired(self) -> int:
        """
        Remove all expired entries from cache.

        Returns:
            Number of entries removed.
        """
        with self._lock:
            expired_keys = [key for key, entry in self._cache.items()
                           if entry.is_expired()]
            for key in expired_keys:
                del self._cache[key]
            if expired_keys:
                logger.info(f"Cleaned up {len(expired_keys)} expired entries")
            return len(expired_keys)

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache stats.
        """
        with self._lock:
            return {
                "size": len(self._cache),
                "max_size": self._max_size,
                "hit_count": self._hit_count,
                "miss_count": self._miss_count,
                "hit_rate": self.hit_rate(),
                "ttl_seconds": self._ttl
            }


# Singleton instance
mem_cache = LRUCache()
