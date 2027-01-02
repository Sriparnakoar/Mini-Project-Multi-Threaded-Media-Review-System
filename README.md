# 🎬 CLI Media Review System

A modular, production-oriented Python command-line application for managing movie, web-show, and song reviews. The project demonstrates authentication, session management, database design, caching, multithreading, software design patterns, and automated testing.

Built using **Python, SQLite, Redis, JWT, ThreadPoolExecutor, Factory Pattern, Observer Pattern, Repository Pattern, and pytest**.

---

## 🚀 Key Features

- **JWT Authentication:** Secure user registration and login with password hashing.
- **Database-Backed Sessions:** Persistent session tracking with revocation support.
- **Independent Terminal Sessions:** Multiple users can log in and work simultaneously in separate PowerShell terminals.
- **Automatic Terminal Identification:** Detects terminal identity using Windows Terminal session IDs or PowerShell process information.
- **SQLite Database:** Persistent storage for users, media, reviews, notifications, favorites, and sessions.
- **Redis TTL Caching:** Redis-based shared caching with a thread-safe in-memory fallback.
- **Multithreaded CSV Imports:** Processes multiple review records concurrently using `ThreadPoolExecutor`.
- **Append-Only Reviews:** Every review submission creates a separate record, preserving review history.
- **Factory Pattern:** Creates different media objects such as movies, web shows, and songs.
- **Observer Pattern:** Automatically generates notifications when users review media that other users have favorited.
- **Repository Pattern:** Separates database operations from business logic.
- **Recommendation System:** Provides media recommendations using application-level recommendation logic.
- **Automated Testing:** Unit tests and optional Redis integration tests using pytest.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application |
| SQLite | Persistent database |
| Redis | Shared TTL caching |
| JWT | Authentication |
| ThreadPoolExecutor | Concurrent CSV processing |
| pytest | Automated testing |
| argparse | CLI argument handling |
| python-dotenv | Environment configuration |
| hashlib | Session ID hashing |
| Factory Pattern | Media object creation |
| Observer Pattern | Notification handling |
| Repository Pattern | Database access abstraction |

---

# 1. Project Setup

### Prerequisites

- Python 3.10+
- pip
- Git
- Redis (optional, for shared caching)
- Docker (optional, for running Redis)

### Step 1: Clone the repository

```powershell
git clone https://github.com/Sriparnakoar/Mini-Project-Multi-Threaded-Media-Review-System.git

cd Mini-Project-Multi-Threaded-Media-Review-System
```

### Step 2: Create a virtual environment

```powershell
py -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create your environment file:

```powershell
Copy-Item .env.example .env
```

Generate a secure JWT secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Add the generated secret to `.env`:

```env
JWT_SECRET=your_generated_secret

CACHE_BACKEND=redis
REDIS_URL=redis://localhost:6379/0
```

For environments without Redis:

```env
CACHE_BACKEND=memory
```

**Security:** Never commit `.env` to GitHub. Keep session files and database files private as well.

### Step 5: Initialize the database

```powershell
python media_review.py --init-db
```

This initializes the SQLite database and its required tables.

---

# 2. Redis Configuration and Testing

Redis provides shared caching between independent CLI processes.

The application supports two cache backends:

- **Redis Cache:** Shared across multiple CLI processes.
- **Memory Cache:** Process-local, thread-safe TTL cache used as a fallback.

### Start Redis using Docker

If you already have a Redis container:

```powershell
docker start media-review-redis
```

Check whether the container is running:

```powershell
docker ps
```

Check Redis connectivity:

```powershell
docker exec -it media-review-redis redis-cli -a MediaReviewRedisLocal2026 ping
```

Expected output:

```text
PONG
```

If you want to create a Redis container for the first time:

```powershell
docker run -d `
  --name media-review-redis `
  -p 6379:6379 `
  redis:7-alpine `
  redis-server --requirepass MediaReviewRedisLocal2026
```

For local development only, replace the example password with your own secret before exposing the service.

### Verify Redis environment configuration

```powershell
if ($env:REDIS_URL) {
    Write-Host "Redis runtime URL configured"
} else {
    Write-Host "Redis runtime URL missing"
}
```

The application reads its runtime configuration from `.env` as well.

### Run Redis integration tests

Redis integration tests use a separate environment variable:

```powershell
$env:REDIS_TEST_URL = "redis://localhost:6379/0"
```

Run the integration tests:

```powershell
python -m pytest tests/test_redis_integration.py -v -rs
```

Run the complete test suite:

```powershell
python -m pytest -v
```

Run tests without Redis:

```powershell
python -m pytest -v --ignore=tests/test_redis_integration.py
```

---

# 3. Authentication and Session Management

The application uses JWT authentication combined with database-backed session management.

### Register a user

```powershell
python media_review.py --register
```

### Login

```powershell
python media_review.py --login
```

After successful authentication, the application automatically associates the current terminal with the logged-in user.

### Check the currently logged-in user

```powershell
python media_review.py --whoami
```

### Logout

```powershell
python media_review.py --logout
```

### Logout from all terminals

```powershell
python media_review.py --logout-all
```

### How session management works

Every successful login creates:

1. A randomly generated opaque session ID.
2. A corresponding session record in the SQLite `sessions` table.
3. A local terminal context file inside `.sessions/`.

The database stores only the SHA-256 hash of the opaque session ID, rather than its raw value.

The local terminal context contains the raw session ID and JWT.

Protected commands validate both:

- JWT authenticity and validity.
- Whether the associated database session remains active.

This provides session revocation through the database.

**Logout behavior:**

| Command | Behavior |
|---|---|
| `--logout` | Revokes the current terminal's session. |
| `--logout-all` | Revokes every active session belonging to the current user. |
| `--whoami` | Displays the currently authenticated user. |

Logging out does not necessarily remove another terminal's local context file immediately. However, its next protected command will fail because the database session has been revoked.

---

# 4. Independent Terminal Sessions

One of the important features of this project is supporting multiple authenticated users simultaneously.

Each terminal maintains its own authentication context.

### Terminal 1 – Alice

Open the first PowerShell window:

```powershell
python media_review.py --login
```

Enter Alice's credentials.

```powershell
python media_review.py --whoami

python media_review.py --review 1 5 "Great movie"
```

### Terminal 2 – Bob

Open another PowerShell window:

```powershell
python media_review.py --login
```

Enter Bob's credentials.

```powershell
python media_review.py --whoami

python media_review.py --review 1 4 "Enjoyed it"
```

Both users can independently execute commands without overwriting each other's terminal authentication context.

### How does the application identify terminals?

The application automatically detects terminal identity using:

1. `WT_SESSION` when running inside Windows Terminal.
2. The Windows process parent chain to identify the persistent PowerShell process when `WT_SESSION` is unavailable.

This means you do not need to manually configure:

```text
MEDIA_REVIEW_TERMINAL_ID
```

### Important session rule

A terminal can have only one logged-in user at a time.

For example, if Alice is logged in and Bob attempts to log in from the same terminal, the application refuses to replace Alice's active session.

To switch users:

```powershell
python media_review.py --logout
python media_review.py --login
```

Alternatively, open another PowerShell window.

---

# 5. Media Management

The application supports three media categories:

- Movies
- Web shows
- Songs

### List all media

```powershell
python media_review.py --list
```

### Limit the number of results

```powershell
python media_review.py --list --limit 5
```

### Search for media

```powershell
python media_review.py --search "inter"
```

### Search with JSON output

```powershell
python media_review.py --search "inter" --format json
```

### Add a movie

```powershell
python media_review.py --add-media movie "Interstellar" "Sci-Fi" "Space exploration"
```

### Add a web show

```powershell
python media_review.py --add-media web_show "Dark" "Thriller" "Time mystery"
```

### Add a song

```powershell
python media_review.py --add-media song "Perfect" "Romance" "A romantic song about finding true love."
```

Adding media requires authentication.

---

# 6. Review Management

### Submit a review

```powershell
python media_review.py --review 1 5 "Excellent story and visuals"
```

The command accepts:

```text
--review MEDIA_ID RATING COMMENT
```

### Append-only review history

The application uses an append-only review submission model.

Every successful review submission creates a new database record with a new review ID.

For example:

```powershell
python media_review.py --review 1 5 "Excellent movie"

python media_review.py --review 1 4 "Good visuals and storyline"
```

Both reviews are preserved as separate records.

The earlier review is not overwritten.

This supports:

- Multiple reviews by the same user.
- Concurrent submissions from different terminals.
- Multiple reviews for the same media item.
- Historical review tracking.

### Display reviews for a media item

```powershell
python media_review.py --show-reviews 1
```

---

# 7. Multithreaded CSV Review Import

The application supports bulk review imports through CSV files using Python's `ThreadPoolExecutor`.

Three CSV formats are supported.

## Format 1: Review existing media

Use this format when the media already exists in the database.

```csv
media_id,rating,comment
1,5,"Mind-blowing movie"
1,4,"A second review for the same media"
2,4,"Great series"
```

Repeated media IDs are valid.

Every CSV row creates a separate review record.

## Format 2: Automatically create missing media

Use this format when media should be created automatically if it does not exist.

```csv
title,media_type,genre,description,rating,comment
Arrival,movie,Sci-Fi,First contact story,4.5,"Thoughtful film"
Dark,web_show,Thriller,Time mystery,5,"Excellent series"
Shape of You,song,Pop,Popular song,4,"Catchy track"
```

The application creates the media when necessary and then processes the corresponding review.

## Format 3: Supply a media ID and create it if missing

```csv
media_id,title,media_type,genre,description,rating,comment
700,Arrival,movie,Sci-Fi,First contact story,4.5,"Thoughtful film"
700,Arrival,movie,Sci-Fi,First contact story,5,"Second opinion"
```

If the media ID already exists, the existing media record is reused.

If it does not exist, the application creates a media record with the supplied ID.

Every CSV row creates a new review.

## Execute bulk import

```powershell
python media_review.py --bulk-review .\reviews.csv --workers 5
```

The application supports a maximum of 32 worker threads.

Example:

```powershell
python media_review.py --bulk-review .\reviews.csv --workers 10
```

### How multithreading works

The application uses `ThreadPoolExecutor` to process independent CSV rows concurrently.

The general execution flow is:

1. Read and validate the CSV file.
2. Prepare individual review tasks.
3. Submit tasks to the thread pool.
4. Each worker processes its assigned row.
5. Each worker obtains its own SQLite database connection.
6. The worker creates or retrieves the required media.
7. The worker inserts a new review record.
8. Successful review submissions trigger notification processing.
9. Results are collected and displayed in the original CSV row order.

### SQLite concurrency handling

The application uses:

- Separate SQLite connections per worker.
- WAL mode for improved reader/writer coexistence.
- SQLite transaction handling.
- A configured busy timeout.

SQLite serializes write transactions safely, even though multiple worker threads process CSV rows concurrently.

**Important:** Multithreading does not mean SQLite executes multiple write transactions simultaneously. SQLite coordinates the writes while allowing concurrent application-level processing.

A media item may remain in the database if its creation succeeds but the corresponding review subsequently fails validation or persistence.

---

# 8. Notification System – Observer Pattern

The application implements the Observer Pattern for review notifications.

When a user submits a new review, the application checks whether other users have favorited the corresponding media.

If matching users exist, notifications are generated for those users.

### Notification workflow

1. A user submits a review.
2. The ReviewService persists the review.
3. The review event is published to the in-process observer.
4. The ReviewNotifier receives the event.
5. The notifier identifies users who favorited the media.
6. NotificationRepository stores notification records in SQLite.
7. Users can retrieve their notifications through the CLI.

The observer is implemented in-process.

**Redis Pub/Sub is not used.** Redis is exclusively used as a caching backend.

### View notification history

```powershell
python media_review.py --notification-history
```

### View notifications

```powershell
python media_review.py --notification 1
```

Notifications are append-only and displayed oldest-first.

Reading notifications does not delete them.

Every new review creates its own notification records for eligible users.

The notification system also avoids notifying the reviewer about their own review.

---

# 9. Favorites

Users can favorite media items.

### Add a favorite

```powershell
python media_review.py --favorite 1
```

The media ID is supplied as the argument.

When another user reviews that media, the Observer notification system can notify the users who favorited it.

---

# 10. Top-Rated Media and Recommendations

### Display top-rated media

```powershell
python media_review.py --top-rated --limit 10
```

### Generate recommendations

```powershell
python media_review.py --recommend --limit 10
```

The recommendation functionality uses the application's implemented recommendation logic to identify relevant media.

---

# 11. Caching Architecture

The project supports interchangeable caching backends.

### Redis cache

Redis provides shared caching across separate CLI processes.

### In-memory cache

The application also provides a thread-safe in-memory TTL cache.

This allows the project to run without Redis.

However, the in-memory cache is process-local. Different CLI processes do not share the same in-memory cache.

### Cache architecture

```text
             ReviewService
                  |
             Cache Interface
                  |
          +-------+-------+
          |               |
      Redis Cache     Memory Cache
          |               |
     Shared Cache     Local Cache
     Across CLI       Within Process
      Processes
```

### Why TTL caching?

TTL (Time To Live) automatically expires cached entries after a configured duration.

This helps prevent cached information from remaining indefinitely.

SQLite remains the persistent source of truth. Redis and memory cache are performance optimizations, not replacements for the database.

---

# 12. Project Architecture

The application follows a modular layered architecture.

```text
                 CLI Layer
                (argparse)
                    |
          +---------+---------+
          |                   |
     Authentication        Services
          |                   |
      AuthService        ReviewService
          |                   |
    SessionRepository    +----+---------+
          |              |              |
        SQLite       MediaRepository  ReviewRepository
                          |              |
                     MediaFactory      SQLite
                                         |
                                  Observer Pattern
                                         |
                                    ReviewNotifier
                                         |
                               NotificationRepository
                                         |
                                       SQLite

                 Cache Interface
                       |
                +------+------+
                |             |
             Redis       Memory Cache

             SQLite Repositories
              |       |       |
            User    Media   Review
           Session Notification Favorites
```

### Main architectural components

| Component | Responsibility |
|---|---|
| CLI | Parses user commands and coordinates application operations |
| AuthService | Handles authentication and login logic |
| SessionRepository | Manages database-backed sessions |
| ReviewService | Coordinates review-related business operations |
| MediaRepository | Handles media persistence |
| ReviewRepository | Handles review persistence |
| UserRepository | Handles user-related database operations |
| NotificationRepository | Persists notifications |
| MediaFactory | Creates media objects based on media type |
| ReviewNotifier | Implements the notification observer |
| Cache Interface | Abstracts Redis and memory caching |

### Design patterns implemented

**1. Factory Pattern**

Used to create different media objects without exposing object-creation logic throughout the application.

**2. Observer Pattern**

Used to notify users when media they have favorited receives a new review.

**3. Repository Pattern**

Separates database access logic from business services.

**4. Cache Abstraction**

Allows the application to switch between Redis and in-memory caching without tightly coupling business logic to a particular cache implementation.

---

# 13. Testing

The project uses pytest for automated testing.

### Run all tests

```powershell
python -m pytest -v
```

### Run tests without Redis

```powershell
python -m pytest -v --ignore=tests/test_redis_integration.py
```

### Run Redis integration tests

First configure the test Redis URL:

```powershell
$env:REDIS_TEST_URL = "redis://localhost:6379/0"
```

Then:

```powershell
python -m pytest tests/test_redis_integration.py -v -rs
```

Redis integration tests require an accessible Redis instance.

### Test coverage areas

- User registration and authentication.
- JWT validation.
- Session creation and revocation.
- Independent terminal sessions.
- Media creation and retrieval.
- Review insertion and history.
- Bulk CSV processing.
- Multithreaded execution.
- Notification generation.
- Favorite management.
- Cache expiration and invalidation.
- Redis integration.

---

# 14. Important Limitations and Security Considerations

1. **SQLite concurrency:** SQLite is suitable for learning projects and modest workloads. PostgreSQL would be more suitable for heavy concurrent writes and multiple application hosts.

2. **Session revocation:** The database is the source of truth for active sessions. Revoked sessions are rejected when protected commands perform session validation.

3. **Terminal identification:** Automatic terminal identification relies on Windows Terminal's `WT_SESSION` or the Windows process parent chain.

4. **One user per terminal:** A terminal can maintain one active logged-in user session at a time.

5. **Append-only reviews:** Every review submission creates a new record. Editing a review is not implemented as a historical versioning workflow.

6. **Notification delivery:** The Observer operates inside the current application process. It is not a distributed event-delivery mechanism.

7. **Cache consistency:** Cache invalidation and concurrent access require careful handling. Redis is a cache rather than the authoritative database.

8. **Logout-all:** Other terminals may retain their local session context files until they next attempt a protected operation.

9. **Recommendation logic:** Recommendations are application-level recommendations, not a trained machine-learning recommendation model.

10. **Deployment security:** Production deployment would require additional hardening, including stronger operational secrets management, appropriate database access controls, and a distributed session and notification strategy if multiple application hosts are introduced.

### Files that should never be committed

```text
.env
.sessions/
*.db
*.sqlite
*.sqlite3
.venv/
__pycache__/
.pytest_cache/
```

---

# 15. Future Improvements

Potential extensions include:

- PostgreSQL integration for larger workloads.
- Redis-backed distributed session management.
- Distributed notification processing.
- Improved recommendation algorithms.
- Review editing with complete audit history.
- Role-based access control.
- Structured logging and monitoring.
- Docker Compose for application and Redis deployment.
- REST API integration using FastAPI.
- CI/CD automation using GitHub Actions.

---

# 16. Running the Application – Quick Reference

| Operation | Command |
|---|---|
| Initialize database | `python media_review.py --init-db` |
| Register | `python media_review.py --register` |
| Login | `python media_review.py --login` |
| Current user | `python media_review.py --whoami` |
| Logout | `python media_review.py --logout` |
| Logout all | `python media_review.py --logout-all` |
| List media | `python media_review.py --list` |
| Search media | `python media_review.py --search "inter"` |
| Add media | `python media_review.py --add-media movie "Inception" "Sci-Fi" "Dreams"` |
| Submit review | `python media_review.py --review 1 5 "Excellent movie"` |
| Show reviews | `python media_review.py --show-reviews 1` |
| Bulk reviews | `python media_review.py --bulk-review .\reviews.csv --workers 5` |
| Top-rated media | `python media_review.py --top-rated --limit 10` |
| Recommendations | `python media_review.py --recommend --limit 10` |
| Favorite media | `python media_review.py --favorite 1` |
| Notifications | `python media_review.py --notification 1` |
| Notification history | `python media_review.py --notification-history` |
| Run tests | `python -m pytest -v` |

---

## 👩‍💻 Project Overview

**CLI Media Review System** demonstrates how a modular Python application can combine authentication, persistent session management, database operations, caching, concurrency, and software design patterns.

The project focuses on separating responsibilities across services and repositories while maintaining SQLite as the persistent source of truth.

It also demonstrates practical concurrency through independent terminal sessions and multithreaded CSV review processing, alongside an event-driven notification mechanism using the Observer Pattern.

**Core Concepts:** Python | OOP | SQLite | Redis | JWT | Multithreading | ThreadPoolExecutor | Factory Pattern | Observer Pattern | Repository Pattern | Caching | pytest

---