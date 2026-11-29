# Vocali Backend

REST API for the Vocali audio platform -- handles user authentication, audio file management, Spotify track search, voice command transcription, and an AI voice agent. Built with FastAPI and PostgreSQL.

## Features

- **Authentication** -- signup, signin, logout, JWT access/refresh tokens
- **Email verification** -- 6-digit confirmation codes with 10-minute expiry via Brevo (Sendinblue)
- **Password reset** -- forgot/confirm password flow with email codes
- **Audio management** -- upload, list (paginated), delete audio files per user
- **Spotify integration** -- search tracks via Spotify Web API (client credentials)
- **AI playlist generation** -- natural language prompt to curated Spotify track list via OpenRouter
- **Voice transcription** -- short audio chunks to text via Groq Whisper (`whisper-large-v3`)
- **AI voice agent** -- free-form voice phrase to a list of app actions via LLM tool calling
- **Protected AI routes** -- voice and AI endpoints require a bearer token and are rate limited per user
- **Async everywhere** -- async database access with SQLAlchemy + asyncpg

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI |
| Language | Python 3.12+ |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy 2 (async) |
| Migrations | Alembic |
| Auth | JWT (python-jose), bcrypt (passlib) |
| Validation | Pydantic v2 |
| Email | Brevo API (sib-api-v3-sdk) + Jinja2 templates |
| Spotify | httpx (async HTTP client) |
| AI | OpenRouter API (openai/gpt-oss-120b), tool calling for the voice agent |
| Speech-to-text | Groq API (whisper-large-v3) |
| Containerization | Docker + Docker Compose |
| Hosting | Render (web service + PostgreSQL) |

## Project Structure

```
vocali_backend/
  main.py              # FastAPI app, middleware, router registration
  models.py            # SQLAlchemy models (User, AudioFile)
  schemas.py           # Pydantic request/response schemas
  database.py          # Async engine and session factory
  auth_utils.py        # Password hashing, JWT creation, user helpers
  security.py          # HTTPBearer and require_user dependency (401 on bad token)
  rate_limit.py        # In-memory per-user rate limiter (429 when exceeded)
  routes/
    auth.py            # Auth endpoints (signup, signin, confirm, reset)
    audio.py           # Audio file endpoints (upload, list, delete)
    spotify.py         # Spotify search and artist image endpoints
    ai.py              # AI playlist generation endpoint
    voice.py           # Voice transcription and voice agent endpoints
  services/
    email_service.py   # Brevo transactional email sender
    spotify_serv.py    # Spotify token caching and track search
    ai_service.py      # OpenRouter AI intent parsing
    whisper_service.py # Groq Whisper transcription
    vocali_agent.py    # Voice agent: tool definitions and tool-calling loop
  templates/
    confirmation.html  # Email verification template
    reset_password.html# Password reset template
alembic/               # Database migration scripts
Dockerfile             # Python 3.12-slim container
docker.compose.yaml    # Backend + PostgreSQL services
docker.compose.dev.yaml# Dev override: mounts source code and enables --reload
```

## Setup

### Prerequisites

- Python 3.12+
- PostgreSQL 16
- [Poetry](https://python-poetry.org/) (or [uv](https://docs.astral.sh/uv/))

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd VocaliI_Interface_backend
poetry install
```

### 2. Configure environment variables

Copy the example and fill in your values:

```bash
cp .env.example .env
```

### 3. Run database migrations

```bash
alembic upgrade head
```

### 4. Start the server

```bash
poetry run uvicorn vocali_backend.main:app --reload
```

The API is available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

### Docker

```bash
docker compose -f docker.compose.yaml up --build
```

This starts the backend on port `8000` and a local PostgreSQL. The database port is not published to the host: the backend reaches it inside the compose network, so `DATABASE_URL` in `.env` must use the host `db` (e.g. `postgresql+asyncpg://postgres:<password>@db:5432/vocali_db`). Tables are created on startup.

For development with auto-reload on file save:

```bash
docker compose -f docker.compose.yaml -f docker.compose.dev.yaml up --build
```

The dev override mounts `vocali_backend/` into the container and runs uvicorn with `--reload`. `WATCHFILES_FORCE_POLLING` is enabled because file change events do not reach the container on Windows. Rebuild (`--build`) only after changing `requirements.txt`.

## Environment Variables

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (async, e.g. `postgresql+asyncpg://user:pass@host/db`) |
| `SECRET_KEY` | JWT signing secret |
| `ALGORITHM` | JWT algorithm (default: `HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token TTL in minutes (default: `15`) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL in days (default: `7`) |
| `BREVO_API_KEY` | Brevo (Sendinblue) API key for transactional emails |
| `BREVO_SENDER_EMAIL` | Sender email address for outgoing emails |
| `SPOTIFY_CLIENT_ID` | Spotify app client ID |
| `SPOTIFY_CLIENT_SECRET` | Spotify app client secret |
| `OPENROUTER_API_KEY` | OpenRouter API key for AI playlist generation and the voice agent |
| `GROQ_API_KEY` | Groq API key for Whisper voice transcription |

## API Endpoints

### Auth (`/auth`)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/signup` | Register a new user |
| POST | `/auth/signin` | Sign in, returns JWT tokens |
| POST | `/auth/confirm-signup` | Verify email with 6-digit code |
| POST | `/auth/resend-confirmation-code` | Resend verification code |
| POST | `/auth/forgot-password` | Request password reset code |
| POST | `/auth/confirm-forgot-password` | Reset password with code |
| POST | `/auth/logout` | Logout (bearer token required) |
| GET | `/auth/me` | Get current user profile |

### Audio (`/audio`)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/audio/upload` | Upload an audio file |
| GET | `/audio/files` | List user's audio files (paginated) |
| DELETE | `/audio/files` | Delete an audio file by `fileKey` |

### Spotify (`/spotify`)

| Method | Endpoint | Description |
|---|---|---|
| GET | `/spotify/search` | Search Spotify tracks by query |
| GET | `/spotify/artist-image` | Get an artist image URL by Spotify artist `id` |

### AI Playlist (`/ai`)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/ai/playlist` | Generate a playlist from a natural language prompt |

Accepts `{ "prompt": "2 hours of chill lo-fi beats" }` (bearer token required). The request flows through two services:

1. **`ai_service.py`** -- sends the prompt to OpenRouter (`openai/gpt-oss-120b`) which extracts `genre`, `bpm_hint`, `duration_minutes`, `tracks_needed`, and a `search_query`. The AI response is parsed as JSON.
2. **`spotify_serv.py`** -- uses the extracted `search_query` to fetch tracks from Spotify in batches (token caching with auto-refresh, graceful handling of 401 and empty responses).

Returns `{ "ai_params": { ... }, "tracks": [ ... ] }` with the requested number of tracks.

### Voice (`/voice`)

Both endpoints require `Authorization: Bearer <access token>` and are rate limited per user.

| Method | Endpoint | Description | Limit |
|---|---|---|---|
| POST | `/voice/transcribe` | Transcribe an audio chunk (`multipart/form-data`, field `audio`); returns `{ "text": "..." }` | 30/min |
| POST | `/voice/agent` | Turn a phrase into app actions; accepts `{ "text": "..." }` | 20/min |

`/voice/transcribe` returns an empty text for chunks under 5 KB and on Groq errors.

`/voice/agent` returns a list of actions for the frontend to run:

```json
{ "actions": [ { "name": "next_track", "args": {} }, { "name": "favorite", "args": {} } ] }
```

Available actions: `play` (`query`), `pause`, `next_track`, `previous_track`, `favorite`, `unfavorite`, `toggle_record`, `set_mood` (`mood_id`: `chill` / `party` / `focus` / `dark`), `generate_playlist` (`prompt`). An empty list means nothing was requested.

The model tends to return one tool call per reply, so `vocali_agent.py` confirms each call and asks again until no more tools are called (at most 5 steps). The agent only chooses actions; it does not execute anything on the server.

## Deployment (Render)

- **Web service:** Docker runtime, root directory empty, `./Dockerfile`. Auto-deploys on every push to `main`.
- **Database:** Render PostgreSQL in the same region as the web service. Use its Internal Database URL with the scheme changed to `postgresql+asyncpg://` as `DATABASE_URL`.
- **Environment:** set all variables from the table above in the service's Environment tab (`.env` is excluded from the image by `.dockerignore`).
- **Health check path:** `/docs` (there is no `/healthz` route).
- When an API contract changes, deploy the backend first, then the frontend.

## Known Limitations

- Uploaded files are stored in `uploads/` inside the container. On Render this disk is wiped on every deploy, so old recordings return 404; use external storage or a Render Disk to keep them.
- Access tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES`. A refresh token is issued on sign-in, but there is no refresh endpoint yet, so protected routes return 401 until the user signs in again.
- Rate limit counters live in process memory: they reset on restart and are not shared between instances.
