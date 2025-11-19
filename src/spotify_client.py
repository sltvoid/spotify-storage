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

    def get_audio_features(self, track_id: str) -> Optional[Dict]:
        """
        Fetch audio features for a track.

        Args:
            track_id: Spotify track ID

        Returns:
            Dictionary with audio features or None if not available
        """
        try:
            features = self.sp.audio_features([track_id])
            if features and features[0]:
                logger.debug(f"Fetched audio features for track {track_id}")
                return features[0]
            else:
                logger.warning(f"No audio features available for track {track_id}")
                return None
        except Exception as e:
            logger.error(f"Error fetching audio features for {track_id}: {e}")
            return None

    def get_audio_features_batch(self, track_ids: List[str]) -> List[Optional[Dict]]:
        """
        Fetch audio features for multiple tracks (up to 100 at once).

        Args:
            track_ids: List of Spotify track IDs (max 100)

        Returns:
            List of audio features dictionaries (may contain None for unavailable tracks)
        """
        try:
            # Spotify API allows max 100 tracks per request
            if len(track_ids) > 100:
                logger.warning(f"Batch size {len(track_ids)} exceeds limit, truncating to 100")
                track_ids = track_ids[:100]

            features = self.sp.audio_features(track_ids)
            logger.info(f"Fetched audio features for {len(track_ids)} tracks")
            return features
        except Exception as e:
            logger.error(f"Error fetching batch audio features: {e}")
            return [None] * len(track_ids)

    def get_artist(self, artist_id: str) -> Optional[Dict]:
        """
        Fetch artist details including genres.

        Args:
            artist_id: Spotify artist ID

        Returns:
            Dictionary with artist data or None if not available
        """
        try:
            artist = self.sp.artist(artist_id)
            logger.debug(f"Fetched artist details for {artist.get('name')}")
            return artist
        except Exception as e:
            logger.error(f"Error fetching artist {artist_id}: {e}")
            return None

    def get_artists_batch(self, artist_ids: List[str]) -> List[Optional[Dict]]:
        """
        Fetch multiple artists at once (up to 50).

        Args:
            artist_ids: List of Spotify artist IDs (max 50)

        Returns:
            List of artist dictionaries
        """
        try:
            # Spotify API allows max 50 artists per request
            if len(artist_ids) > 50:
                logger.warning(f"Batch size {len(artist_ids)} exceeds limit, truncating to 50")
                artist_ids = artist_ids[:50]

            result = self.sp.artists(artist_ids)
            artists = result.get('artists', [])
            logger.info(f"Fetched details for {len(artists)} artists")
            return artists
        except Exception as e:
            logger.error(f"Error fetching batch artists: {e}")
            return [None] * len(artist_ids)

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
