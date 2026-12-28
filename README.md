# CLI Media Review System

A modular Python CLI project using SQLite, JWT authentication, Redis TTL caching (with an in-memory TTL backend for local testing), multithreaded CSV imports, Factory Pattern, Observer Pattern, and pytest.

## 1. Setup (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a unique secret. Generate one with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste it as `JWT_SECRET=...`. Do not commit `.env`.

## 2. Initialize and add starter media

```powershell
python media_review.py --init-db
python media_review.py --add-media movie "Interstellar" "Sci-Fi" "Space exploration"
python media_review.py --add-media web_show "Dark" "Sci-Fi" "Time-travel mystery"
python media_review.py --add-media song "Bohemian Rhapsody" "Rock" "Classic rock song"
```

## 3. Register and log in

```powershell
python media_review.py --register
python media_review.py --login
```

Login prints a signed JWT. Set it in the current PowerShell session:

```powershell
$env:MEDIA_REVIEW_TOKEN = "paste-token-here"
```

Token expires after `JWT_EXPIRY_MINUTES` (default 60). Register/login are interactive so passwords are not placed in shell history. Review writes require a valid, unexpired token. Read-only browsing commands do not.

## 4. Commands

```powershell
python media_review.py --list
python media_review.py --search "inter"
python media_review.py --review 1 4.5 "Excellent story"
python media_review.py --bulk-review reviews.csv --workers 5
python media_review.py --top-rated
python media_review.py --recommend 1
python media_review.py --favorite 1
python media_review.py --notification 1
python media_review.py --show-reviews 1
```

CSV format (header names are required; one authenticated user owns all rows):

```csv
media_id,rating,comment
1,5,"Mind-blowing sci-fi movie"
2,4.5,"Amazing visuals and score"
3,5,"Great nostalgic thriller"
```

`UNIQUE(user_id, media_id)` means a user's later review of the same item updates their previous review rather than creating duplicates. Multiple rows in one CSV can be processed concurrently; duplicate media IDs from the same user will resolve to the last database write, so avoid duplicate IDs in a single import if ordering matters.

## 5. Cache: local TTL first, Redis in production

Default `.env`:
```env
CACHE_BACKEND=memory
CACHE_TTL_SECONDS=120
```
This uses a thread-safe process-local TTL cache for learning/testing; it requires no Docker or Redis installation. It is per process, not shared between multiple CLI processes.

When Redis is available, install requirements and configure:
```env
CACHE_BACKEND=redis
REDIS_URL=redis://localhost:6379/0
REDIS_KEY_PREFIX=media-review:
CACHE_TTL_SECONDS=120
```
For hosted Redis, use the provider's TLS URL, credentials, and certificate requirements, stored in environment variables/secrets. Do not hardcode credentials. Redis is a cache only; SQLite remains the source of truth. Cache entries are invalidated after review writes. If Redis is unavailable at startup, the application logs the failure and falls back to memory. For multi-process production, use Redis so all CLI processes share the same cache.

## 6. Architecture

```text
media_review/
  cache/          Cache interface, TTL memory cache, Redis adapter/factory
  database/       SQLite connection and schema
  patterns/       MediaFactory and Observer event/notifier
  repositories/   SQL access (users, media, reviews, notifications)
  security/       PBKDF2 password hashing and JWT handling
  services/       Authentication and review business logic
  cli.py          Argument parsing and command orchestration
tests/            Unit/integration tests
data/             SQLite database created at runtime
```

- **Factory:** `MediaFactory` validates movie/web_show/song types.
- **Observer:** a review event notifies subscribed `ReviewNotifier`; durable notification rows are created for users who favorited the media. Notifications are retrieved when that user invokes the CLI.
- **Concurrency:** bulk review imports use `ThreadPoolExecutor`; each repository operation opens its own SQLite connection. SQLite serializes writes, `BEGIN IMMEDIATE`, `busy_timeout`, and bounded retry handle contention. This is safe for a small CLI workload; use PostgreSQL for high-write production workloads.
- **JWT:** HS256 signed tokens include subject, issue time and expiry. Tokens are checked for every review/favorite/bulk write. Read-only commands do not require a token.
- **Security:** passwords use salted PBKDF2-HMAC-SHA256; never store plaintext passwords. Use a secret manager and rotate JWT secrets in deployment.

## 7. Tests

```powershell
python -m pip install pytest
python -m pytest -v
```

## 8. Git workflow

```powershell
git init
git add .
git commit -m "Initial modular media review CLI"
git switch -c feature/auth
# implement and test
git add .
git commit -m "Add JWT authentication"
git switch main
git merge feature/auth
```

Use small feature branches, meaningful commits, `.gitignore`, and never commit `.env`, tokens, or database files.

## Production hardening notes

This is a production-oriented learning baseline, not a substitute for deployment review. Before exposing it to untrusted users: add rate limiting for login, account lockout, audit logging, backup/restore, migrations, secret management, structured monitoring, role-based authorization for media administration, and move from SQLite to a server database for concurrent multi-host writes. The CLI is a local trusted interface; JWT bearer tokens should be protected like passwords.


# 1. Switch to development
git switch development

# 2. Pull latest changes
git pull origin development

# 3. Make code changes

# 4. Run tests
pytest -v

# 5. Stage changes
git add .

# 6. Commit
git commit -m "Improve review notification system"

# 7. Push
git push origin development