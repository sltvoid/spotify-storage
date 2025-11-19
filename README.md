# Spotify Storage

A persistent Python service that collects your Spotify listening history hourly and stores it in a PostgreSQL database. Designed to run continuously in Kubernetes.

## Features

- **Hourly Data Collection**: Automatically fetches your recently played tracks every hour
- **Deduplication**: Uses timestamp-based unique constraints to prevent duplicate entries
- **Persistent Storage**: Stores all listening history in PostgreSQL
- **Containerized**: Docker-ready with Kubernetes deployment manifests
- **Scalable**: Built with SQLAlchemy ORM for easy schema evolution

## Architecture

```
┌─────────────────┐
│   Kubernetes    │
│    Deployment   │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────┐
│   Spotify Storage Service   │
│  (Python + APScheduler)     │
│                             │
│  ┌────────────────────┐    │
│  │  Hourly Scheduler  │    │
│  └─────────┬──────────┘    │
│            │                │
│  ┌─────────▼──────────┐    │
│  │  Spotify API Client │   │
│  │  (Recently Played)  │   │
│  └─────────┬──────────┘    │
│            │                │
│  ┌─────────▼──────────┐    │
│  │  Data Collector    │    │
│  │  (Deduplication)   │    │
│  └─────────┬──────────┘    │
└────────────┼───────────────┘
             │
             ▼
     ┌───────────────┐
     │  PostgreSQL   │
     │   Database    │
     └───────────────┘
```

## Database Schema

### Tables

1. **tracks** - Song metadata
   - `id` (Spotify track ID)
   - `name`, `artist_name`, `album_name`
   - `duration_ms`, `popularity`, `explicit`

2. **play_history** - Time-series listening data
   - `played_at` (unique timestamp)
   - `track_id` (foreign key to tracks)
   - `context_type`, `context_uri` (playlist, album, etc.)

3. **user_profile** - Your Spotify profile
   - `id`, `display_name`, `email`, `country`, `product`

## Setup

### Prerequisites

1. **Spotify Developer Account**
   - Go to https://developer.spotify.com/dashboard
   - Create a new app
   - Note your `Client ID` and `Client Secret`
   - Add `http://localhost:8888/callback` to Redirect URIs

2. **PostgreSQL Database**
   - Running PostgreSQL instance (VM or cloud)
   - Database created (e.g., `spotify_data`)
   - User credentials with read/write access

### Local Development

1. **Clone and setup**
   ```bash
   git clone <your-repo>
   cd spotify-storage
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

4. **Run locally**
   ```bash
   python main.py
   ```

   On first run, it will open a browser for Spotify OAuth authorization.

### Docker Build

```bash
# Build image
docker build -t spotify-storage:latest .

# Run locally with Docker
docker run --env-file .env spotify-storage:latest
```

### Kubernetes Deployment

1. **Create namespace**
   ```bash
   kubectl apply -f k8s/namespace.yaml
   ```

2. **Create secrets**
   ```bash
   kubectl create secret generic spotify-storage-secret \
     --from-literal=spotify-client-id=YOUR_CLIENT_ID \
     --from-literal=spotify-client-secret=YOUR_CLIENT_SECRET \
     --from-literal=db-password=YOUR_DB_PASSWORD \
     -n spotify-storage
   ```

3. **Update ConfigMap**
   Edit `k8s/configmap.yaml` with your PostgreSQL host/port/database name.

4. **Deploy**
   ```bash
   kubectl apply -f k8s/configmap.yaml
   kubectl apply -f k8s/pvc.yaml
   kubectl apply -f k8s/deployment.yaml
   ```

5. **Verify**
   ```bash
   kubectl get pods -n spotify-storage
   kubectl logs -f deployment/spotify-storage -n spotify-storage
   ```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SPOTIFY_CLIENT_ID` | Spotify app client ID | Required |
| `SPOTIFY_CLIENT_SECRET` | Spotify app client secret | Required |
| `SPOTIFY_REDIRECT_URI` | OAuth redirect URI | `http://localhost:8888/callback` |
| `DB_HOST` | PostgreSQL host | `localhost` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_NAME` | Database name | `spotify_data` |
| `DB_USER` | Database user | `postgres` |
| `DB_PASSWORD` | Database password | Required |
| `LOG_LEVEL` | Logging level | `INFO` |
| `FETCH_INTERVAL_MINUTES` | Collection interval | `60` |

## How It Works

### Data Collection Flow

1. **Scheduler starts** - APScheduler runs every hour
2. **Query last timestamp** - Checks most recent `played_at` in database
3. **Fetch from Spotify** - Gets up to 50 recently played tracks after that timestamp
4. **Process tracks**:
   - Upsert track metadata to `tracks` table
   - Insert play events to `play_history` table
   - Database unique constraint prevents duplicates
5. **Log statistics** - Reports new tracks, new plays, and duplicates

### Deduplication Strategy

The `play_history` table has a **unique constraint on `played_at`**:
- Each hourly fetch attempts to insert all 50 tracks
- If `played_at` already exists, the database rejects it (no duplicates)
- Efficient and reliable - no manual checking needed

### Edge Cases

- **Heavy listening (>50 songs/hour)**: Might miss some tracks between hourly checks
  - Solution: Reduce `FETCH_INTERVAL_MINUTES` to 30 or 15
- **No listening for days**: All fetches return the same 50 tracks
  - Solution: All duplicates are safely ignored
- **Spotify API limits**: Rate limited to 180 requests/minute
  - Solution: Current usage is ~1 request/hour (well under limit)

## Monitoring

### Check Logs
```bash
# Kubernetes
kubectl logs -f deployment/spotify-storage -n spotify-storage

# Docker
docker logs -f <container-id>
```

### Database Queries

```sql
-- Check total plays collected
SELECT COUNT(*) FROM play_history;

-- Most played tracks
SELECT t.name, t.artist_name, COUNT(*) as play_count
FROM play_history ph
JOIN tracks t ON ph.track_id = t.id
GROUP BY t.id, t.name, t.artist_name
ORDER BY play_count DESC
LIMIT 10;

-- Listening activity by hour
SELECT DATE_TRUNC('hour', played_at) as hour, COUNT(*) as plays
FROM play_history
GROUP BY hour
ORDER BY hour DESC
LIMIT 24;
```

## Troubleshooting

### "Missing required configuration" error
- Ensure all environment variables in `.env` are set
- Check that secrets are created in Kubernetes

### "Authentication failed" error
- Verify Spotify Client ID and Secret are correct
- Ensure redirect URI matches exactly in Spotify Dashboard

### "Database connection failed" error
- Check PostgreSQL is running and accessible
- Verify database credentials and host/port
- Test connection: `psql -h <host> -U <user> -d <database>`

### Pod keeps restarting
- Check logs: `kubectl logs <pod-name> -n spotify-storage`
- Verify all secrets and configmaps are applied
- Ensure database is accessible from the cluster

## Development

### Project Structure
```
spotify-storage/
├── src/
│   ├── __init__.py
│   ├── models.py          # SQLAlchemy database models
│   ├── spotify_client.py  # Spotify API wrapper
│   ├── collector.py       # Data collection logic
│   ├── scheduler.py       # APScheduler jobs
│   └── config.py          # Configuration management
├── k8s/                   # Kubernetes manifests
├── main.py                # Application entry point
├── requirements.txt       # Python dependencies
├── Dockerfile             # Container image definition
└── README.md
```

### Adding New Data Sources

To collect additional Spotify data (e.g., top tracks, playlists):

1. Add method to `SpotifyClient` (src/spotify_client.py)
2. Create database model in `src/models.py`
3. Add collection method to `DataCollector` (src/collector.py)
4. Schedule new job in `SpotifyScheduler` (src/scheduler.py)

## License

MIT

## Contributing

Issues and pull requests welcome!
