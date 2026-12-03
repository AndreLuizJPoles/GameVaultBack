# GameVault API (Phase 5)

Backend for GameVault: auth, profiles, RAWG catalog, ratings, library, favorites, reviews, lists, rankings, social (follows/feed/notifications), plus **stats, recommendations, achievements, and library export**.

## Stack

- Python 3.12
- FastAPI + Pydantic v2
- SQLAlchemy 2 + Alembic
- PostgreSQL 16
- Redis
- Argon2 password hashing
- JWT in httpOnly cookies
- bleach (plain-text XSS sanitization)
- Docker Compose (api, db, redis, mailhog)
- Supabase Storage (optional; required for image uploads)

## Quick start

### 1. Create `.env`

```bash
cp .env.example .env
```

Set at least:

| Variable | Notes |
|----------|--------|
| `SECRET_KEY` | Long random string |
| `RAWG_API_KEY` | From https://rawg.io/apidocs |
| `FRONTEND_ORIGIN` | Default `http://localhost:5173` (Vite) |
| `ENVIRONMENT` | `development` locally; `production` in deploy |
| `COOKIE_SECURE` | `false` locally; **`true` in production (HTTPS)** |
| `COOKIE_DOMAIN` | Optional shared cookie domain |
| `DATABASE_URL` | Async SQLAlchemy URL (`postgresql+asyncpg://...`) |
| `REDIS_URL` | Redis connection URL |

Uploads (avatars, banners, review attachments, list covers):

- `SUPABASE_URL`
- `SUPABASE_SERVICE_KEY`
- `SUPABASE_BUCKET` (default `avatars` / `gamevault`)

If Supabase env vars are missing, upload endpoints return **HTTP 503**.

For local Docker, keep `DATABASE_URL` and `REDIS_URL` pointing at service names `db` and `redis`.

### 2. Run with Docker Compose

```bash
docker compose up --build
```

On startup the API container runs `alembic upgrade head`, then starts Uvicorn with reload.

| Service | Port |
|---------|------|
| API     | 8000 |
| Postgres| 5432 |
| Redis   | 6379 |
| Mailhog SMTP | 1025 |
| Mailhog UI   | 8025 |

### 3. Migrations

```bash
docker compose exec api alembic upgrade head
# or generate a new revision after model changes:
docker compose exec api alembic revision --autogenerate -m "describe change"
```

| Phase | Revision |
|-------|----------|
| 1 Foundation | `20260322_0001_phase1_foundation` |
| 2 Catalog / ratings | `20260322_0002_phase2_catalog_ratings` |
| 3 Content | `20260322_0003_phase3_content` |
| 4 Social | `20260322_0004_phase4_social` |
| 5 Refinement | `20260322_0005_phase5_refinement` (`user_achievements`) |

### 4. Smoke tests

```bash
curl http://localhost:8000/api/v1/health

curl -i -c cookies.txt -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"demo@example.com\",\"username\":\"demo_user\",\"password\":\"securepass1\",\"display_name\":\"Demo\"}"
```

## Auth cookies and CORS

- Cookies: `access_token`, `refresh_token` (httpOnly, SameSite=lax)
- `COOKIE_SECURE=true` in production so cookies are HTTPS-only
- CORS is restricted to `FRONTEND_ORIGIN` with credentials enabled
- Set `FRONTEND_ORIGIN` to your deployed frontend origin (scheme + host, no trailing slash)

## Privacy defaults

`user_profiles.privacy_settings` keys (all default **true** when missing):

| Key | Meaning |
|-----|---------|
| `profile_public` | Public profile visible; if false, only owner sees profile + sub-resources (404 for others), including **stats** |
| `show_library` | Library list visible on public profile |
| `show_ratings` | Ratings / favorites visible |
| `show_lists` | Public lists index visible |
| `show_followers` | Followers / following lists visible |

Owner always sees their own data regardless of flags.

## Production behavior

- `ENVIRONMENT=production` (or `prod`): OpenAPI docs disabled; unhandled exceptions return a generic `500` without stack traces
- Health check: `GET /api/v1/health`
- Dockerfile runs as non-root user `app` without `--reload`

## Tests

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Unix:
# source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Tests use in-memory SQLite with dependency overrides (no Docker required).

## Deploy

### Docker image

```bash
docker build -t gamevault-api .
docker run --env-file .env -p 8000:8000 gamevault-api
```

Run migrations before or on boot: `alembic upgrade head`.

### Render

`render.yaml` is a Blueprint starter (web + Postgres). After create:

1. Set `SECRET_KEY`, `RAWG_API_KEY`, `FRONTEND_ORIGIN`, `COOKIE_SECURE=true`, `ENVIRONMENT=production`
2. Point `REDIS_URL` at a Redis instance
3. Ensure `DATABASE_URL` uses `postgresql+asyncpg://` (rewrite `postgres://` if needed)
4. Run `alembic upgrade head` once (release command or one-off shell)

### Railway

1. New project from this repo (Dockerfile)
2. Add PostgreSQL + Redis plugins
3. Set env vars as in `.env.example` (`ENVIRONMENT=production`, `COOKIE_SECURE=true`)
4. Map `DATABASE_URL` to asyncpg and set `REDIS_URL`
5. Deploy; run `alembic upgrade head` via Railway shell or a release phase

## API overview

Base path: `/api/v1`

### Auth / health

- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/logout`
- `POST /auth/refresh`
- `GET  /auth/me`
- `POST /auth/forgot-password`
- `POST /auth/reset-password`
- `POST /auth/verify-email`
- `GET  /health`

### Users / profiles

- `PATCH /users/me`
- `POST  /users/me/avatar` / `POST /users/me/banner`
- `DELETE /users/me`
- `GET   /users/{username}`
- `GET   /users/{username}/library|reviews|lists|ratings|favorites|followers|following`
- `GET   /users/me/favorite-games` / `PUT /users/me/favorite-games`

### Follows / feed / notifications

- `POST|DELETE /follows/{username}` · `GET /follows/status/{username}`
- `GET /feed`
- `GET /notifications` · unread-count · read-all · `PATCH /notifications/{id}/read`

### Games / ratings / library / reviews / lists / rankings

Catalog search/discover, ratings CRUD, library CRUD, reviews, lists, Bayesian rankings (unchanged from Phases 2–3).

### Phase 5 — stats / recommendations / achievements / export

- `GET /stats/me` — library by status, ratings count/avg, reviews/lists counts, followers/following, hours played sum, genre breakdown
- `GET /users/{username}/stats` — same payload when `profile_public` allows (owner always)
- `GET /recommendations/me` — genre/tag-based suggestions from ratings/library favorites; fallback reason `"Em alta"`
- `GET /achievements/me` — unlocked + locked definitions (persists unlock timestamps in `user_achievements`)
- `GET /library/export` — JSON download (`Content-Disposition: attachment`) of library + ratings

### Stats response shape

```json
{
  "library_by_status": {"wishlist": 1, "playing": 2, "paused": 0, "abandoned": 0, "finished": 0, "completed_100": 0},
  "library_total": 3,
  "ratings_count": 2,
  "ratings_average": 8.5,
  "reviews_count": 1,
  "lists_count": 0,
  "followers_count": 1,
  "following_count": 0,
  "hours_played_sum": 40.5,
  "genre_breakdown": [{"name": "Action", "slug": "action", "count": 2}]
}
```

### Achievements

Keys include: `first_rating`, `first_review`, `first_list`, `library_10`, `library_50`, `ratings_10`, `social_first_follow`, `hours_100`, `finished_5`.

## Contract notes for frontend

### Author / owner public brief

```json
{
  "id": "uuid",
  "username": "demo_user",
  "display_name": "Demo",
  "avatar_url": "https://...|null"
}
```

### Recommendation item

`GameListItem` fields plus `reason` (e.g. `"Porque você curte action"` or `"Em alta"`).

### Other notes

- Rating/library/review/list game refs use the **local** game UUID
- Creating a review with `score` upserts the user's rating for that game
- Uploads need Supabase; otherwise **503**
