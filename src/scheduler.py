"""Scheduler for periodic Spotify data collection."""

import logging
import time
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.collector import DataCollector
from src.spotify_client import SpotifyClient
from src.models import get_session, get_engine

logger = logging.getLogger(__name__)


class SpotifyScheduler:
    """Manages scheduled collection jobs."""

    def __init__(self, config: dict):
        """Initialize scheduler with configuration."""
        self.config = config
        self.scheduler = BlockingScheduler()
        self.engine = None
        self.spotify_client = None

        # Initialize components
        self._init_components()

    def _init_components(self):
        """Initialize database and Spotify client."""
        # Initialize database
        db_url = (
            f"postgresql://{self.config['DB_USER']}:{self.config['DB_PASSWORD']}"
            f"@{self.config['DB_HOST']}:{self.config['DB_PORT']}/{self.config['DB_NAME']}"
        )
        logger.info(f"Connecting to database at {self.config['DB_HOST']}:{self.config['DB_PORT']}")

        from src.models import init_db
        self.engine = init_db(db_url)
        logger.info("Database initialized successfully")

        # Initialize Spotify client
        self.spotify_client = SpotifyClient(
            client_id=self.config['SPOTIFY_CLIENT_ID'],
            client_secret=self.config['SPOTIFY_CLIENT_SECRET'],
            redirect_uri=self.config['SPOTIFY_REDIRECT_URI']
        )
        logger.info("Spotify client initialized successfully")

    def collect_job(self):
        """Job that runs on schedule to collect data."""
        logger.info("Starting scheduled data collection")

        try:
            session = get_session(self.engine)
            collector = DataCollector(self.spotify_client, session)

            # Collect recently played tracks
            stats = collector.collect_recently_played()
            logger.info(f"Collection stats: {stats}")

            session.close()
            logger.info("Data collection completed successfully")

        except Exception as e:
            logger.error(f"Error in collection job: {e}", exc_info=True)

    def update_profile_job(self):
        """Job to update user profile (runs less frequently)."""
        logger.info("Starting profile update")

        try:
            session = get_session(self.engine)
            collector = DataCollector(self.spotify_client, session)

            # Update user profile
            collector.update_user_profile()

            session.close()
            logger.info("Profile update completed successfully")

        except Exception as e:
            logger.error(f"Error in profile update job: {e}", exc_info=True)

    def start(self):
        """Start the scheduler."""
        # Get interval from config (default 60 minutes)
        interval_minutes = int(self.config.get('FETCH_INTERVAL_MINUTES', 60))

        # Schedule recently played collection
        self.scheduler.add_job(
            self.collect_job,
            trigger=IntervalTrigger(minutes=interval_minutes),
            id='collect_recently_played',
            name='Collect Recently Played Tracks',
            replace_existing=True
        )
        logger.info(f"Scheduled recently played collection every {interval_minutes} minutes")

        # Schedule profile update (daily)
        self.scheduler.add_job(
            self.update_profile_job,
            trigger=IntervalTrigger(hours=24),
            id='update_profile',
            name='Update User Profile',
            replace_existing=True
        )
        logger.info("Scheduled profile update every 24 hours")

        # Run initial collection immediately
        logger.info("Running initial data collection...")
        self.collect_job()
        self.update_profile_job()

        # Start scheduler (blocking)
        logger.info("Starting scheduler - application is now running")
        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("Scheduler stopped")
            self.scheduler.shutdown()
