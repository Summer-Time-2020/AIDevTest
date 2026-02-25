"""HTTP server for API Key Service."""
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from config.config import config
from storage.redis_client import redis_client, RedisClient
from cleanup.expired_key_cleaner import expired_key_cleaner
from middleware import rate_limit_middleware, auth_middleware
from router import router


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager - handles startup and shutdown."""
    # Startup
    logger.info("Starting API Key Service...")
    logger.info(f"Redis: {config.REDIS_HOST}:{config.REDIS_PORT}")
    logger.info(f"Cache: {'enabled' if config.CACHE_ENABLED else 'disabled'}")
    logger.info(f"Rate Limiting: {'enabled' if config.RATE_LIMIT_ENABLED else 'disabled'}")

    try:
        # Connect to Redis
        await redis_client.connect()
        logger.info("Successfully connected to Redis")
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")
        raise

    # Start cleanup task if enabled
    if config.CLEANUP_ENABLED:
        await expired_key_cleaner.start()
        logger.info("Started expired key cleanup task")

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        redis_healthy = await redis_client.ping()
        cache_stats = None
        if config.CACHE_ENABLED:
            from cache.mem_cache import mem_cache
            cache_stats = mem_cache.get_stats()

        return JSONResponse(
            status_code=200 if redis_healthy else 503,
            content={
                "status": "healthy" if redis_healthy else "unhealthy",
                "version": "1.0.0",
                "redis": "healthy" if redis_healthy else "unhealthy",
                "cache": cache_stats,
                "config": {
                    "cache_enabled": config.CACHE_ENABLED,
                    "rate_limit_enabled": config.RATE_LIMIT_ENABLED,
                    "cleanup_enabled": config.CLEANUP_ENABLED
                }
            }
        )

    logger.info("API Key Service started successfully")

    yield

    # Shutdown
    logger.info("Shutting down API Key Service...")

    # Stop cleanup task
    if config.CLEANUP_ENABLED:
        await expired_key_cleaner.stop()
        logger.info("Stopped expired key cleanup task")

    # Disconnect from Redis
    await redis_client.disconnect()
    logger.info("Disconnected from Redis")

    logger.info("API Key Service shutdown complete")


def create_app() -> FastAPI:
    """
    Create and configure FastAPI application.

    Returns:
        Configured FastAPI application.
    """
    # Create FastAPI app
    app = FastAPI(
        title="API Key Service",
        description="Temporary API key management service",
        version="1.0.0",
        lifespan=lifespan
    )

    # Add middleware in order
    # Note: Order matters - first middleware wraps all subsequent ones
    app.add_middleware(
        "fastapi.middleware.cors.CORSMiddleware",
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Custom middleware via route wrapper
    @app.middleware("http")
    async def rate_limit_wrapper(request, call_next):
        """Rate limit middleware wrapper."""
        return await rate_limit_middleware.rate_limit_middleware(request, call_next)

    @app.middleware("http")
    async def auth_wrapper(request, call_next):
        """Authentication middleware wrapper."""
        return await auth_middleware.auth_middleware(request, call_next)

    # Log middleware
    @app.middleware("http")
    async def log_requests(request, call_next):
        """Log all requests."""
        logger.info(f"{request.method} {request.url.path}")
        response = await call_next(request)
        logger.info(f"Response status: {response.status_code}")
        return response

    # Include API routes
    app.include_router(router)

    return app


# Create app instance
app = create_app()


async def run_server():
    """Run the HTTP server."""
    import uvicorn

    uvicorn_config = uvicorn.Config(
        app=app,
        host=config.SERVER_HOST,
        port=config.SERVER_PORT,
        log_level="info",
        access_log=False  # We handle logging in middleware
    )

    server = uvicorn.Server(uvicorn_config)

    logger.info(f"Starting server on http://{config.SERVER_HOST}:{config.SERVER_PORT}")
    await server.serve()


if __name__ == "__main__":
    asyncio.run(run_server())
