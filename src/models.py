"""Database models for Spotify data storage."""

from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, BigInteger, Boolean, DateTime, Float,
    ForeignKey, UniqueConstraint, create_engine, Table
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker

Base = declarative_base()


class Track(Base):
    """Stores track metadata."""
    __tablename__ = 'tracks'

    id = Column(String(22), primary_key=True)  # Spotify track ID
    name = Column(String(500), nullable=False)
    duration_ms = Column(Integer, nullable=False)
    popularity = Column(Integer)
    explicit = Column(Boolean, default=False)

    # Artist info (foreign key to Artist table)
    artist_id = Column(String(22), ForeignKey('artists.id'))
    artist_name = Column(String(500))  # Denormalized for convenience

    # Album info
    album_id = Column(String(22))
    album_name = Column(String(500))
    album_release_date = Column(String(50))

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    play_history = relationship("PlayHistory", back_populates="track")
    audio_features = relationship("AudioFeatures", back_populates="track", uselist=False)
    artist = relationship("Artist", back_populates="tracks")

    def __repr__(self):
        return f"<Track(id='{self.id}', name='{self.name}', artist='{self.artist_name}')>"


class PlayHistory(Base):
    """Stores individual play events - the time-series data."""
    __tablename__ = 'play_history'

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    track_id = Column(String(22), ForeignKey('tracks.id'), nullable=False)
    played_at = Column(DateTime, nullable=False, unique=True)  # Unique constraint for deduplication

    # Context information
    context_type = Column(String(50))  # playlist, album, artist, etc.
    context_uri = Column(String(200))

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    track = relationship("Track", back_populates="play_history")

    __table_args__ = (
        UniqueConstraint('played_at', name='uq_played_at'),
    )

    def __repr__(self):
        return f"<PlayHistory(track_id='{self.track_id}', played_at='{self.played_at}')>"


class UserProfile(Base):
    """Stores user profile information (updated less frequently)."""
    __tablename__ = 'user_profile'

    id = Column(String(100), primary_key=True)  # Spotify user ID
    display_name = Column(String(200))
    email = Column(String(200))
    country = Column(String(10))
    product = Column(String(50))  # premium, free, etc.
    followers = Column(Integer)

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<UserProfile(id='{self.id}', display_name='{self.display_name}')>"


class Artist(Base):
    """Stores artist information including genres."""
    __tablename__ = 'artists'

    id = Column(String(22), primary_key=True)  # Spotify artist ID
    name = Column(String(500), nullable=False)
    popularity = Column(Integer)
    followers = Column(Integer)

    # Genres stored as comma-separated string (could normalize to separate table if needed)
    genres = Column(String(1000))

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    tracks = relationship("Track", back_populates="artist")

    def __repr__(self):
        return f"<Artist(id='{self.id}', name='{self.name}')>"

    @property
    def genre_list(self):
        """Return genres as a list."""
        return self.genres.split(',') if self.genres else []

    @genre_list.setter
    def genre_list(self, value):
        """Set genres from a list."""
        self.genres = ','.join(value) if value else None


class AudioFeatures(Base):
    """Stores Spotify audio features/analysis for tracks."""
    __tablename__ = 'audio_features'

    track_id = Column(String(22), ForeignKey('tracks.id'), primary_key=True)

    # Audio features (all 0.0 to 1.0 except where noted)
    danceability = Column(Float)       # 0.0 to 1.0
    energy = Column(Float)             # 0.0 to 1.0
    key = Column(Integer)              # 0 to 11 (C, C#, D, etc.)
    loudness = Column(Float)           # Typically -60 to 0 dB
    mode = Column(Integer)             # 0 = minor, 1 = major
    speechiness = Column(Float)        # 0.0 to 1.0
    acousticness = Column(Float)       # 0.0 to 1.0
    instrumentalness = Column(Float)   # 0.0 to 1.0
    liveness = Column(Float)           # 0.0 to 1.0
    valence = Column(Float)            # 0.0 to 1.0 (positivity)
    tempo = Column(Float)              # BPM (typically 50-200)
    time_signature = Column(Integer)   # 3, 4, 5, 6, 7
    duration_ms = Column(Integer)      # Track length in milliseconds

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    track = relationship("Track", back_populates="audio_features")

    def __repr__(self):
        return f"<AudioFeatures(track_id='{self.track_id}', energy={self.energy}, valence={self.valence})>"


def get_engine(db_url: str):
    """Create database engine."""
    return create_engine(db_url, echo=False, pool_pre_ping=True)


def get_session(engine):
    """Create database session."""
    Session = sessionmaker(bind=engine)
    return Session()


def init_db(db_url: str):
    """Initialize database tables."""
    engine = get_engine(db_url)
    Base.metadata.create_all(engine)
    return engine
