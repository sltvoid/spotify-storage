"""Main entry point for Spotify Storage application."""

import logging
import sys

from src.config import get_config, validate_config, setup_logging
from src.scheduler import SpotifyScheduler

logger = logging.getLogger(__name__)


def main():
    """Main application entry point."""
    # Load configuration
    config = get_config()

    # Setup logging
    setup_logging(config['LOG_LEVEL'])

    logger.info("=" * 60)
    logger.info("Spotify Storage - Persistent Data Collection Service")
    logger.info("=" * 60)

    # Validate configuration
    try:
        validate_config(config)
        logger.info("Configuration validated successfully")
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    # Initialize and start scheduler
    try:
        scheduler = SpotifyScheduler(config)
        logger.info("Scheduler initialized, starting data collection...")
        scheduler.start()  # This blocks until interrupted

    except KeyboardInterrupt:
        logger.info("Received shutdown signal, stopping application...")
        sys.exit(0)

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
