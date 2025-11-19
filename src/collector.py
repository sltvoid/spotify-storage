"""Data collection service for Spotify listening history."""

import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from src.models import Track, PlayHistory, UserProfile, Artist, AudioFeatures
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
            new_track_ids = []  # Track IDs that need audio features enrichment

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
                    new_track_ids.append(track_data['id'])  # Mark for enrichment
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

            # Enrich new tracks with audio features and artist data
            if new_track_ids:
                logger.info(f"Enriching {len(new_track_ids)} new tracks with comprehensive data...")
                enrichment_stats = self.enrich_new_tracks(new_track_ids)
                stats.update(enrichment_stats)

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

    def enrich_track_with_audio_features(self, track_id: str) -> bool:
        """
        Fetch and store audio features for a track.

        Args:
            track_id: Spotify track ID

        Returns:
            True if features were fetched and stored, False otherwise
        """
        try:
            # Check if we already have audio features for this track
            existing = self.db_session.query(AudioFeatures).filter_by(track_id=track_id).first()
            if existing:
                logger.debug(f"Audio features already exist for track {track_id}")
                return False

            # Fetch audio features from Spotify
            features_data = self.spotify_client.get_audio_features(track_id)
            if not features_data:
                logger.warning(f"No audio features available for track {track_id}")
                return False

            # Create AudioFeatures record
            audio_features = AudioFeatures(
                track_id=track_id,
                danceability=features_data.get('danceability'),
                energy=features_data.get('energy'),
                key=features_data.get('key'),
                loudness=features_data.get('loudness'),
                mode=features_data.get('mode'),
                speechiness=features_data.get('speechiness'),
                acousticness=features_data.get('acousticness'),
                instrumentalness=features_data.get('instrumentalness'),
                liveness=features_data.get('liveness'),
                valence=features_data.get('valence'),
                tempo=features_data.get('tempo'),
                time_signature=features_data.get('time_signature'),
                duration_ms=features_data.get('duration_ms')
            )

            self.db_session.add(audio_features)
            self.db_session.commit()
            logger.debug(f"Stored audio features for track {track_id}")
            return True

        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error enriching track {track_id} with audio features: {e}")
            return False

    def enrich_artist(self, artist_id: str) -> bool:
        """
        Fetch and store artist details including genres.

        Args:
            artist_id: Spotify artist ID

        Returns:
            True if artist data was fetched and stored, False otherwise
        """
        try:
            # Check if we already have this artist
            existing = self.db_session.query(Artist).filter_by(id=artist_id).first()

            # Fetch artist data from Spotify
            artist_data = self.spotify_client.get_artist(artist_id)
            if not artist_data:
                logger.warning(f"No artist data available for {artist_id}")
                return False

            if not existing:
                # Create new Artist record
                artist = Artist(
                    id=artist_data['id'],
                    name=artist_data.get('name'),
                    popularity=artist_data.get('popularity'),
                    followers=artist_data.get('followers', {}).get('total', 0),
                    genres=','.join(artist_data.get('genres', []))
                )
                self.db_session.add(artist)
                logger.debug(f"Created artist record for {artist.name}")
            else:
                # Update existing artist
                existing.name = artist_data.get('name')
                existing.popularity = artist_data.get('popularity')
                existing.followers = artist_data.get('followers', {}).get('total', 0)
                existing.genres = ','.join(artist_data.get('genres', []))
                existing.updated_at = datetime.utcnow()
                logger.debug(f"Updated artist record for {existing.name}")

            self.db_session.commit()
            return True

        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error enriching artist {artist_id}: {e}")
            return False

    def enrich_new_tracks(self, track_ids: list) -> dict:
        """
        Fetch audio features and artist data for a list of new tracks.
        Uses batch API calls for efficiency.

        Args:
            track_ids: List of track IDs that need enrichment

        Returns:
            Dictionary with enrichment statistics
        """
        if not track_ids:
            return {'audio_features_added': 0, 'artists_added': 0}

        stats = {
            'audio_features_added': 0,
            'artists_added': 0
        }

        try:
            # Batch fetch audio features (100 at a time)
            for i in range(0, len(track_ids), 100):
                batch = track_ids[i:i+100]
                features_list = self.spotify_client.get_audio_features_batch(batch)

                for track_id, features_data in zip(batch, features_list):
                    if not features_data:
                        continue

                    # Check if already exists
                    existing = self.db_session.query(AudioFeatures).filter_by(track_id=track_id).first()
                    if existing:
                        continue

                    audio_features = AudioFeatures(
                        track_id=track_id,
                        danceability=features_data.get('danceability'),
                        energy=features_data.get('energy'),
                        key=features_data.get('key'),
                        loudness=features_data.get('loudness'),
                        mode=features_data.get('mode'),
                        speechiness=features_data.get('speechiness'),
                        acousticness=features_data.get('acousticness'),
                        instrumentalness=features_data.get('instrumentalness'),
                        liveness=features_data.get('liveness'),
                        valence=features_data.get('valence'),
                        tempo=features_data.get('tempo'),
                        time_signature=features_data.get('time_signature'),
                        duration_ms=features_data.get('duration_ms')
                    )
                    self.db_session.add(audio_features)
                    stats['audio_features_added'] += 1

            self.db_session.commit()
            logger.info(f"Added audio features for {stats['audio_features_added']} tracks")

            # Get unique artist IDs from the tracks
            artist_ids = set()
            for track_id in track_ids:
                track = self.db_session.query(Track).filter_by(id=track_id).first()
                if track and track.artist_id:
                    artist_ids.add(track.artist_id)

            # Batch fetch artists (50 at a time)
            artist_ids_list = list(artist_ids)
            for i in range(0, len(artist_ids_list), 50):
                batch = artist_ids_list[i:i+50]
                artists_list = self.spotify_client.get_artists_batch(batch)

                for artist_data in artists_list:
                    if not artist_data:
                        continue

                    artist_id = artist_data['id']
                    existing = self.db_session.query(Artist).filter_by(id=artist_id).first()

                    if not existing:
                        artist = Artist(
                            id=artist_data['id'],
                            name=artist_data.get('name'),
                            popularity=artist_data.get('popularity'),
                            followers=artist_data.get('followers', {}).get('total', 0),
                            genres=','.join(artist_data.get('genres', []))
                        )
                        self.db_session.add(artist)
                        stats['artists_added'] += 1
                    else:
                        # Update existing
                        existing.name = artist_data.get('name')
                        existing.popularity = artist_data.get('popularity')
                        existing.followers = artist_data.get('followers', {}).get('total', 0)
                        existing.genres = ','.join(artist_data.get('genres', []))
                        existing.updated_at = datetime.utcnow()

            self.db_session.commit()
            logger.info(f"Added/updated {stats['artists_added']} artists")

            return stats

        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error enriching tracks: {e}", exc_info=True)
            return stats
