"""Unit tests for LRU Cache."""
import pytest
import time
from cache.mem_cache import LRUCache, CacheEntry


@pytest.fixture
def cache():
    """Create a test cache instance."""
    return LRUCache(max_size=3, ttl=1)


class TestCacheEentry:
    """Test suite for CacheEntry."""

    def test_not_expired(self):
        """Test cache entry is not expired."""
        entry = CacheEntry("test_key", {"data": "value"})
        assert not entry.is_expired()

    def test_expired(self):
        """Test cache entry is expired."""
        entry = CacheEntry("test_key", {"data": "value"}, ttl=0)
        assert entry.is_expired()


class TestLRUCache:
    """Test suite for LRU Cache."""

    def test_set_and_get(self, cache):
        """Test basic set and get operations."""
        cache.set("key1", {"value": "data1"})
        result = cache.get("key1")
        assert result == {"value": "data1"}

    def test_get_nonexistent(self, cache):
        """Test getting non-existent key."""
        result = cache.get("nonexistent")
        assert result is None

    def test_update_existing(self, cache):
        """Test updating existing key."""
        cache.set("key1", {"value": "data1"})
        cache.set("key1", {"value": "data2"})
        result = cache.get("key1")
        assert result == {"value": "data2"}

    def test_lru_eviction(self, cache):
        """Test LRU eviction when capacity is reached."""
        cache.set("key1", {"value": "data1"})
        cache.set("key2", {"value": "data2"})
        cache.set("key3", {"value": "data3"})

        # Access key1 to make it MRU
        cache.get("key1")

        # Add key4, should evict key2 (LRU)
        cache.set("key4", {"value": "data4"})

        assert cache.get("key1") is not None  # MRU
        assert cache.get("key2") is None  # Evicted (LRU)
        assert cache.get("key3") is not None
        assert cache.get("key4") is not None

    def test_expiration(self, cache):
        """Test cache entry expiration."""
        cache.set("key1", {"value": "data1"})
        result = cache.get("key1")
        assert result is not None

        # Wait for expiration
        time.sleep(1.1)
        result = cache.get("key1")
        assert result is None

    def test_delete(self, cache):
        """Test delete operation."""
        cache.set("key1", {"value": "data1"})
        deleted = cache.delete("key1")
        result = cache.get("key1")
        assert deleted is True
        assert result is None

    def test_delete_nonexistent(self, cache):
        """Test deleting non-existent key."""
        deleted = cache.delete("nonexistent")
        assert deleted is False

    def test_clear(self, cache):
        """Test clear operation."""
        cache.set("key1", {"value": "data1"})
        cache.set("key2", {"value": "data2"})
        cache.clear()
        assert cache.size() == 0
        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_size(self, cache):
        """Test size calculation."""
        assert cache.size() == 0
        cache.set("key1", {"value": "data1"})
        assert cache.size() == 1
        cache.set("key2", {"value": "data2"})
        assert cache.size() == 2

    def test_hit_rate(self, cache):
        """Test hit rate calculation."""
        cache.set("key1", {"value": "data1"})
        cache.get("key1")  # Hit
        cache.get("key1")  # Hit
        cache.get("nonexistent")  # Miss
        cache.get("nonexistent2")  # Miss

        hit_rate = cache.hit_rate()
        assert hit_rate == 50.0  # 2 hits / 4 total

    def test_hit_rate_no_requests(self, cache):
        """Test hit rate when no requests made."""
        assert cache.hit_rate() == 0.0

    def test_cleanup_expired(self, cache):
        """Test cleaning up expired entries."""
        cache.set("key1", {"value": "data1"})
        cache.set("key2", {"value": "data2"})

        # Wait for expiration
        time.sleep(1.1)
        removed = cache.cleanup_expired()
        assert removed == 2
        assert cache.size() == 0

    def test_get_stats(self, cache):
        """Test getting cache statistics."""
        cache.set("key1", {"value": "data1"})
        cache.get("key1")
        cache.get("nonexistent")

        stats = cache.get_stats()
        assert stats["size"] == 1
        assert stats["max_size"] == 3
        assert stats["hit_count"] == 1
        assert stats["miss_count"] == 1
        assert stats["hit_rate"] == 50.0
        assert stats["ttl_seconds"] == 1

    def test_access_updates_lru_order(self, cache):
        """Test that accessing keys updates LRU order."""
        cache.set("key1", {"value": "data1"})
        cache.set("key2", {"value": "data2"})
        cache.set("key3", {"value": "data3"})

        # Access key2 to make it MRU
        cache.get("key2")

        # Add key4, should evict key1 (now LRU)
        cache.set("key4", {"value": "data4"})

        assert cache.get("key1") is None  # Evicted
        assert cache.get("key2") is not None  # Still present
        assert cache.get("key3") is not None
        assert cache.get("key4") is not None

    def test_thread_safety(self, cache):
        """Test that cache operations are thread-safe."""
        import threading

        def worker(key):
            for _ in range(100):
                cache.set(key, {f"data": key})
                cache.get(key)

        threads = [threading.Thread(target=worker, args=(f"key{i}",)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Verify cache is in consistent state
        assert cache.size() <= 3  # Max size
        stats = cache.get_stats()
        assert stats["hit_count"] + stats["miss_count"] == 500
