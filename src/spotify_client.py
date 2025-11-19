"""Spotify API client for fetching listening history."""

import logging
from datetime import datetime
from typing import List, Dict, Optional
import spotipy
from spotipy.oauth2 import SpotifyOAuth

logger = logging.getLogger(__name__)


class SpotifyClient:
    """Wrapper for Spotify API operations."""

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        """Initialize Spotify client with OAuth2."""
        self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            scope="user-read-recently-played user-read-playback-state user-read-email",
            cache_path=".spotify_cache",
            open_browser=False
        ))
        logger.info("Spotify client initialized")

    def get_recently_played(self, limit: int = 50, after: Optional[int] = None) -> List[Dict]:
        """
        Fetch recently played tracks.

        Args:
            limit: Number of tracks to fetch (max 50)
            after: Unix timestamp in milliseconds. Returns tracks played after this time.

        Returns:
            List of play history items with track data and played_at timestamps
        """
        try:
            params = {'limit': limit}
            if after:
                params['after'] = after

            results = self.sp.current_user_recently_played(**params)
            items = results.get('items', [])

            logger.info(f"Fetched {len(items)} recently played tracks")
            return items

        except Exception as e:
            logger.error(f"Error fetching recently played tracks: {e}")
            raise

    def get_current_user_profile(self) -> Dict:
        """Fetch current user's profile information."""
        try:
            profile = self.sp.current_user()
            logger.info(f"Fetched profile for user: {profile.get('display_name')}")
            return profile
        except Exception as e:
            logger.error(f"Error fetching user profile: {e}")
            raise

    def get_currently_playing(self) -> Optional[Dict]:
        """Fetch currently playing track (if any)."""
        try:
            currently_playing = self.sp.current_playback()
            if currently_playing:
                logger.info("Fetched currently playing track")
            return currently_playing
        except Exception as e:
            logger.error(f"Error fetching currently playing: {e}")
            raise

    @staticmethod
    def parse_track_data(item: Dict) -> Dict:
        """
        Parse Spotify API track item into database-friendly format.

        Args:
            item: Raw item from recently_played API

        Returns:
            Dictionary with track and play_history data
        """
        track = item['track']
        played_at_str = item['played_at']

        # Parse played_at timestamp (ISO 8601 format)
        played_at = datetime.fromisoformat(played_at_str.replace('Z', '+00:00'))

        # Extract track metadata
        track_data = {
            'id': track['id'],
            'name': track['name'],
            'duration_ms': track['duration_ms'],
            'popularity': track.get('popularity'),
            'explicit': track.get('explicit', False),
            'artist_id': track['artists'][0]['id'] if track['artists'] else None,
            'artist_name': track['artists'][0]['name'] if track['artists'] else 'Unknown',
            'album_id': track['album']['id'],
            'album_name': track['album']['name'],
            'album_release_date': track['album'].get('release_date'),
        }

        # Extract play context
        context = item.get('context')
        play_data = {
            'track_id': track['id'],
            'played_at': played_at,
            'context_type': context.get('type') if context else None,
            'context_uri': context.get('uri') if context else None,
        }

        return {
            'track': track_data,
            'play': play_data
        }
