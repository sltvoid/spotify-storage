"""Data collection service for Spotify listening history."""

import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from src.models import Track, PlayHistory, UserProfile
from src.spotify_client import SpotifyClient

logger = logging.getLogger(__name__)


class DataCollector:
    """Handles fetching and storing Spotify data."""

    def __init__(self, spotify_client: SpotifyClient, db_session: Session):
        """Initialize data collector."""
        self.spotify_client = spotify_client
        self.db_session = db_session

    def collect_recently_played(self) -> dict:
        """
        Fetch recently played tracks and store them in the database.

        Returns:
            Dictionary with collection statistics
        """
        try:
            # Get the last played_at timestamp from database
            last_play = self.db_session.query(PlayHistory).order_by(
                PlayHistory.played_at.desc()
            ).first()

            # Convert to milliseconds timestamp if we have a previous play
            after_ms = None
            if last_play:
                after_ms = int(last_play.played_at.timestamp() * 1000)
                logger.info(f"Fetching tracks played after {last_play.played_at}")

            # Fetch recently played from Spotify
            items = self.spotify_client.get_recently_played(limit=50, after=after_ms)

            if not items:
                logger.info("No new tracks to process")
                return {
                    'total_fetched': 0,
                    'new_tracks': 0,
                    'new_plays': 0,
                    'duplicates': 0
                }

            # Process each item
            new_tracks = 0
            new_plays = 0
            duplicates = 0

            for item in items:
                parsed = SpotifyClient.parse_track_data(item)
                track_data = parsed['track']
                play_data = parsed['play']

                # Upsert track (insert or update if exists)
                track = self.db_session.query(Track).filter_by(id=track_data['id']).first()
                if not track:
                    track = Track(**track_data)
                    self.db_session.add(track)
                    new_tracks += 1
                else:
                    # Update track metadata (popularity, etc. might change)
                    for key, value in track_data.items():
                        if key != 'id':  # Don't update primary key
                            setattr(track, key, value)

                # Insert play history (will skip duplicates via unique constraint)
                play_history = PlayHistory(**play_data)
                try:
                    self.db_session.add(play_history)
                    self.db_session.flush()  # Try to commit this play
                    new_plays += 1
                except IntegrityError:
                    # Duplicate played_at timestamp - skip
                    self.db_session.rollback()
                    duplicates += 1
                    continue

            # Commit all changes
            self.db_session.commit()

            stats = {
                'total_fetched': len(items),
                'new_tracks': new_tracks,
                'new_plays': new_plays,
                'duplicates': duplicates
            }

            logger.info(f"Collection complete: {stats}")
            return stats

        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error collecting recently played: {e}", exc_info=True)
            raise

    def update_user_profile(self) -> bool:
        """
        Fetch and update user profile information.

        Returns:
            True if successful
        """
        try:
            profile_data = self.spotify_client.get_current_user_profile()

            profile = self.db_session.query(UserProfile).filter_by(
                id=profile_data['id']
            ).first()

            if not profile:
                profile = UserProfile(
                    id=profile_data['id'],
                    display_name=profile_data.get('display_name'),
                    email=profile_data.get('email'),
                    country=profile_data.get('country'),
                    product=profile_data.get('product'),
                    followers=profile_data.get('followers', {}).get('total', 0)
                )
                self.db_session.add(profile)
                logger.info(f"Created new user profile: {profile.display_name}")
            else:
                # Update existing profile
                profile.display_name = profile_data.get('display_name')
                profile.email = profile_data.get('email')
                profile.country = profile_data.get('country')
                profile.product = profile_data.get('product')
                profile.followers = profile_data.get('followers', {}).get('total', 0)
                profile.updated_at = datetime.utcnow()
                logger.info(f"Updated user profile: {profile.display_name}")

            self.db_session.commit()
            return True

        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error updating user profile: {e}", exc_info=True)
            raise
