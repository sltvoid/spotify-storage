"""Configuration management."""

import os
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def get_config() -> dict:
    """Load configuration from environment variables."""
    return {
        # Spotify API
        'SPOTIFY_CLIENT_ID': os.getenv('SPOTIFY_CLIENT_ID'),
        'SPOTIFY_CLIENT_SECRET': os.getenv('SPOTIFY_CLIENT_SECRET'),
        'SPOTIFY_REDIRECT_URI': os.getenv('SPOTIFY_REDIRECT_URI', 'http://localhost:8888/callback'),

        # Database
        'DB_HOST': os.getenv('DB_HOST', 'localhost'),
        'DB_PORT': os.getenv('DB_PORT', '5432'),
        'DB_NAME': os.getenv('DB_NAME', 'spotify_data'),
        'DB_USER': os.getenv('DB_USER', 'postgres'),
        'DB_PASSWORD': os.getenv('DB_PASSWORD'),

        # Application
        'LOG_LEVEL': os.getenv('LOG_LEVEL', 'INFO'),
        'FETCH_INTERVAL_MINUTES': os.getenv('FETCH_INTERVAL_MINUTES', '60'),
    }


def validate_config(config: dict) -> bool:
    """Validate required configuration values."""
    required = [
        'SPOTIFY_CLIENT_ID',
        'SPOTIFY_CLIENT_SECRET',
        'DB_HOST',
        'DB_NAME',
        'DB_USER',
        'DB_PASSWORD',
    ]

    missing = [key for key in required if not config.get(key)]

    if missing:
        raise ValueError(f"Missing required configuration: {', '.join(missing)}")

    return True


def setup_logging(log_level: str = 'INFO'):
    """Configure application logging."""
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Set library log levels
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('apscheduler').setLevel(logging.INFO)
