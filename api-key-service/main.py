"""Main entry point for API Key Service."""
import asyncio
import logging
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    """Main function to start the API Key Service."""
    try:
        logger.info("========================================")
        logger.info("  API Key Service - Starting...")
        logger.info("========================================")

        # Import and run the server
        from server.server import run_server

        await run_server()

    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
