"""Application configuration for API Key Service."""
import os
from typing import Optional


class AppConfig:
    """Application configuration with environment variable support."""

    # Redis Configuration
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD", None)
    REDIS_POOL_SIZE: int = int(os.getenv("REDIS_POOL_SIZE", "50"))
    REDIS_TIMEOUT: int = int(os.getenv("REDIS_TIMEOUT", "5"))

    # Key Configuration
    KEY_PREFIX: str = os.getenv("KEY_PREFIX", "eph_")
    KEY_TTL_MAX: int = int(os.getenv("KEY_TTL_MAX", "31536000"))  # 1 year in seconds
    KEY_MAX_REQUESTS_MAX: int = int(os.getenv("KEY_MAX_REQUESTS_MAX", "1000000"))

    # Cache Configuration
    CACHE_ENABLED: bool = os.getenv("CACHE_ENABLED", "true").lower() == "true"
    CACHE_TTL: int = int(os.getenv("CACHE_TTL", "60"))  # 60 seconds
    CACHE_MAX_SIZE: int = int(os.getenv("CACHE_MAX_SIZE", "10000"))

    # Rate Limit Configuration
    RATE_LIMIT_ENABLED: bool = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
    RATE_LIMIT_ALGORITHM: str = os.getenv("RATE_LIMIT_ALGORITHM", "token_bucket")
    RATE_LIMIT_PER_IP: int = int(os.getenv("RATE_LIMIT_PER_IP", "1000"))
    RATE_LIMIT_PER_KEY: int = int(os.getenv("RATE_LIMIT_PER_KEY", "5000"))
    RATE_LIMIT_WINDOW: int = int(os.getenv("RATE_LIMIT_WINDOW", "60"))

    # Cleanup Configuration
    CLEANUP_ENABLED: bool = os.getenv("CLEANUP_ENABLED", "true").lower() == "true"
    CLEANUP_INTERVAL: int = int(os.getenv("CLEANUP_INTERVAL", "300"))  # 5 minutes
    CLEANUP_BATCH_SIZE: int = int(os.getenv("CLEANUP_BATCH_SIZE", "100"))

    # Server Configuration
    SERVER_HOST: str = os.getenv("SERVER_HOST", "0.0.0.0")
    SERVER_PORT: int = int(os.getenv("SERVER_PORT", "8000"))


# Singleton instance
config = AppConfig()
