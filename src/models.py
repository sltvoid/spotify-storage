"""Database models for Spotify data storage."""

from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, BigInteger, Boolean, DateTime,
    ForeignKey, UniqueConstraint, create_engine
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

    # Artist info (simplified - storing primary artist)
    artist_id = Column(String(22))
    artist_name = Column(String(500))

    # Album info
    album_id = Column(String(22))
    album_name = Column(String(500))
    album_release_date = Column(String(50))

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    play_history = relationship("PlayHistory", back_populates="track")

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
