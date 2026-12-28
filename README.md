# CLI Media Review System

A modular Python CLI application built using SQLite, JWT authentication, Redis TTL caching, multithreaded CSV imports, Factory Pattern, Observer Pattern, and pytest.

## 1. Setup (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Generate a secure JWT secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Add the generated secret to `.env`.

## 2. Environment Configuration

Configure your `.env` file:

```env
JWT_SECRET=your_generated_secret
JWT_EXPIRY_MINUTES=60

CACHE_BACKEND=redis
CACHE_TTL_SECONDS=120

REDIS_URL=redis://localhost:6379/0
REDIS_KEY_PREFIX=media-review:
```

If your local Redis container requires password authentication, configure `REDIS_URL` with your Redis password:

```env
REDIS_URL=redis://:<your-redis-password>@localhost:6379/0
```

**Important:**
- Never commit `.env` to Git.
- Do not hardcode Redis credentials in Python source files.
- Use environment variables or a secret manager for credentials.
- For local testing without Docker, set `CACHE_BACKEND=memory`.

## 3. Start Redis Using Docker

Check whether Docker is running:

```powershell
docker ps
```

Start Redis if the container already exists but is stopped:

```powershell
docker start media-review-redis
```

Verify the Redis connection:

```powershell
docker exec media-review-redis redis-cli PING
```

Expected output:

```text
PONG
```

For password-protected Redis:

```powershell
docker exec media-review-redis redis-cli -a <your-redis-password> --no-auth-warning PING
```

## 4. Initialize Database and Add Starter Media

Initialize SQLite:

```powershell
python media_review.py --init-db
```

Add sample media:

```powershell
python media_review.py --add-media movie "Interstellar" "Sci-Fi" "Space exploration"

python media_review.py --add-media web_show "Dark" "Sci-Fi" "Time-travel mystery"

python media_review.py --add-media song "Bohemian Rhapsody" "Rock" "Classic rock song"
```

## 5. User Registration and JWT Session Management

Register a user:

```powershell
python media_review.py --register
```

Log in:

```powershell
python media_review.py --login
```

After successful login, the application stores the generated JWT access token in the local `session.json` file.

Example session structure:

```json
{
    "access_token": "<generated-jwt-token>"
}
```

The token is generated dynamically. You should not manually write your JWT token into `.env`.

### Why use session.json?

- `.env` stores application configuration and secrets.
- `session.json` stores the current user's authentication session.
- The JWT token is generated after successful authentication.
- The application uses the stored token for authenticated operations.
- Logging out should clear the local session file.

### Important security rules

Never commit the following files:

```text
.env
session.json
data/media_review.db
data/media_review.db-wal
data/media_review.db-shm
```

Add them to `.gitignore`.

If multiple CLI terminals are used for different users, remember that they share the same `session.json` file. Save each user's token separately in the respective PowerShell session when testing concurrent users, and pass it using `--token` if your CLI requires that option.

JWT tokens expire after the configured `JWT_EXPIRY_MINUTES` (default: 60).

## 6. Available CLI Commands

### Media browsing

```powershell
python media_review.py --list

python media_review.py --search "inter"

python media_review.py --show-reviews 1
```

### Review management

```powershell
python media_review.py --review 1 4.5 "Excellent story"
```

### Bulk review import

```powershell
python media_review.py --bulk-review reviews.csv --workers 5
```

CSV format:

```csv
media_id,rating,comment
1,5,"Mind-blowing sci-fi movie"
2,4.5,"Amazing visuals and score"
3,5,"Great nostalgic thriller"
```

All rows in one CSV import belong to the authenticated user.

### Top-rated media

```powershell
python media_review.py --top-rated
```

The command calculates average ratings and review counts for media items.

### Personalized recommendations

```powershell
python media_review.py --recommend
```

If supported by your CLI, specify a result limit:

```powershell
python media_review.py --recommend --limit 10
```

### Favorites and notifications

```powershell
python media_review.py --favorite 1

python media_review.py --notification 1
```

Notifications are generated when another user reviews media that a user has favorited.

## 7. Redis TTL Caching

Redis is used to cache frequently accessed review data.

Configuration:

```env
CACHE_BACKEND=redis
CACHE_TTL_SECONDS=120
REDIS_KEY_PREFIX=media-review:
```

### Cache workflow

1. The application receives a request to retrieve reviews.
2. It checks Redis for the cached data.
3. If the data exists, it returns the cached result.
4. If the data does not exist, it queries SQLite.
5. The result is stored in Redis with the configured TTL.
6. When a review is created or updated, the corresponding cache entry is invalidated.

### Redis vs SQLite

| Redis | SQLite |
|---|---|
| Temporary cache | Permanent application database |
| Fast data retrieval | Persistent storage |
| TTL-based expiration | Data remains until changed or deleted |
| Shared cache across CLI processes | Source of truth |

If Redis is unavailable during application startup, the application can fall back to the in-memory TTL cache, according to its configured fallback implementation.

The in-memory cache is process-local and is not shared across multiple CLI processes.

## 8. Architecture

```text
media_review/
│
├── cache/
│   ├── Cache interface
│   ├── TTL memory cache
│   ├── Redis adapter
│   └── Cache factory
│
├── database/
│   ├── SQLite connection
│   └── Database schema
│
├── patterns/
│   ├── MediaFactory
│   └── Observer / ReviewNotifier
│
├── repositories/
│   ├── User repository
│   ├── Media repository
│   ├── Review repository
│   └── Notification repository
│
├── security/
│   ├── Password hashing
│   └── JWT handling
│
├── services/
│   ├── Authentication service
│   └── Review service
│
└── cli.py

tests/
data/
```

### Factory Pattern

The `MediaFactory` creates and validates different media types:

- Movies
- Web shows
- Songs

### Observer Pattern

When a user submits a review:

1. A review event is generated.
2. The `ReviewNotifier` receives the event.
3. The system identifies users who favorited the reviewed media.
4. Notification records are stored in SQLite.
5. Users can retrieve their notifications through the CLI.

The Observer implementation runs within the application process. It does not require Redis Pub/Sub.

### Multithreading

Bulk CSV imports use `ThreadPoolExecutor`.

Each repository operation opens its own SQLite connection.

SQLite serializes writes. The application uses transaction handling, `busy_timeout`, and bounded retries to handle write contention.

This design is suitable for a small CLI workload. PostgreSQL is a better choice for high-write production workloads.

### JWT Authentication

- JWT tokens use HS256 signing.
- Tokens contain subject, issue time, and expiration information.
- Passwords are hashed using PBKDF2-HMAC-SHA256.
- Authenticated write operations require a valid, unexpired token.
- Read-only commands do not require authentication.
- Session tokens are stored locally in `session.json`.

## 9. Testing

Install pytest:

```powershell
python -m pip install pytest
```

Run the complete test suite:

```powershell
python -m pytest -v
```

Run a particular test file:

```powershell
python -m pytest tests/test_cache.py -v
```

Test Redis connectivity:

```powershell
docker exec media-review-redis redis-cli PING
```

Test the Redis cache implementation through Python:

```powershell
@'
from media_review.cache.factory import build_cache

cache = build_cache()

print("Cache:", type(cache).__name__)

cache.set("test:key", {"message": "Redis working"}, 120)

print("Retrieved:", cache.get("test:key"))
'@ | python -
```

## 10. Git Workflow

Switch to the development branch:

```powershell
git switch development
```

Pull the latest changes:

```powershell
git pull origin development
```

Make your code changes.

Run tests:

```powershell
python -m pytest -v
```

Stage changes:

```powershell
git add .
```

Commit:

```powershell
git commit -m "Improve review notification system"
```

Push:

```powershell
git push origin development
```

Use feature branches for independent functionality and meaningful commit messages.

## 11. Production Hardening

This project is a production-oriented learning baseline, not a substitute for a full deployment security review.

Before exposing it to untrusted users, consider:

- Login rate limiting and account lockout.
- Audit logging.
- Database backups and recovery.
- Database migrations.
- Secret management and JWT secret rotation.
- Structured monitoring.
- Role-based authorization for media administration.
- PostgreSQL for concurrent multi-host writes.
- Secure session and token lifecycle management.

Protect JWT tokens like passwords. Never commit `.env`, `session.json`, access tokens, or database files to Git.


### Multi-user Authentication Using Multiple PowerShell Terminals

The application supports testing multiple authenticated users through separate CLI terminals.

Since `session.json` stores the latest logged-in user's token, save each user's JWT into a separate PowerShell variable immediately after login.

**Terminal 1 – Alice**

Register and log in as Alice:

```powershell
python media_review.py --login
```

Extract Alice's JWT:

```powershell
$aliceToken = (Get-Content session.json -Raw | ConvertFrom-Json).access_token
```

Use Alice's token explicitly:

```powershell
python media_review.py --review 1 5 "Excellent movie" --token $aliceToken
```

**Terminal 2 – Bob**

Log in as Bob:

```powershell
python media_review.py --login
```

Extract Bob's JWT:

```powershell
$bobToken = (Get-Content session.json -Raw | ConvertFrom-Json).access_token
```

Submit a review using Bob's token:

```powershell
python media_review.py --review 2 4 "Review submitted from terminal two" --token $bobToken
```

**Terminal 3 – Carol**

Log in as Carol:

```powershell
python media_review.py --login
```

Extract Carol's JWT:

```powershell
$carolToken = (Get-Content session.json -Raw | ConvertFrom-Json).access_token
```

Submit a review using Carol's token:

```powershell
python media_review.py --review 3 5 "Review submitted from terminal three" --token $carolToken
```

### Testing concurrent users

Each PowerShell terminal maintains its own token variable. The explicit `--token` argument allows each command to authenticate as the intended user, even when another terminal has overwritten `session.json`.

Example:

```powershell
# Terminal 1 – Alice
python media_review.py --review 1 5 "Review submitted from terminal one" --token $aliceToken

# Terminal 2 – Bob
python media_review.py --review 2 4 "Review submitted from terminal two" --token $bobToken

# Terminal 3 – Carol
python media_review.py --review 3 5 "Review submitted from terminal three" --token $carolToken
```

**Important:**
- PowerShell variables are local to their respective terminal sessions.
- Extract the token immediately after each successful login.
- Do not copy JWT tokens into source code or commit them to Git.
- The `--token` option explicitly selects the user identity for an authenticated CLI operation.
- Each user's review is associated with their authenticated user ID.
- Tokens expire according to `JWT_EXPIRY_MINUTES`; log in again when they expire.

$keys = docker exec media-review-redis redis-cli -a MediaReviewRedisLocal2026 --no-auth-warning --scan --pattern "media-review:*"