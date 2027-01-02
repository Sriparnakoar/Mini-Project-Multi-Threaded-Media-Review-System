CLI Media Review System
A modular Python CLI project using SQLite, JWT authentication, database-backed sessions,
Redis TTL caching (with an in-memory fallback), multithreaded CSV review imports,
Factory Pattern, Observer Pattern, repositories, services, and pytest.
1. Setup (Windows PowerShell)
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
Generate a JWT secret and place it in .env:
python -c "import secrets; print(secrets.token_urlsafe(48))"
Set JWT_SECRET to the generated value. Never commit .env.

Start Redis if you want shared caching. Otherwise set CACHE_BACKEND=memory.
The memory cache is process-local; Redis is shared by CLI processes.

Initialize the database:
python media_review.py --init-db
2. Authentication and independent terminal sessions
Register and log in:
python media_review.py --register
python media_review.py --login
python media_review.py --whoami
There is no --profile, --token, or repeated user ID argument. After login,
the application associates the terminal with a session automatically.

Each successful login creates:
- a random opaque session ID;
- a row in the SQLite sessions table, linked to users.id;
- a local terminal context file under .sessions/.
Only a SHA-256 hash of the opaque session ID is stored in SQLite. The local
context file contains the raw session ID and JWT. Protected commands check both
the JWT and the active database session, so logging out can revoke the session.

Commands:
python media_review.py --whoami
python media_review.py --logout
python media_review.py --logout-all
--logout revokes only the session associated with the current terminal.
--logout-all revokes every active session belonging to the currently logged-in
user. Other terminals will be rejected the next time they run a protected command.

Open separate PowerShell windows to test concurrent users:

Terminal 1
python media_review.py --login
# enter Alice's credentials
python media_review.py --whoami
python media_review.py --review 1 5 "Great movie"
Terminal 2
python media_review.py --login
# enter Bob's credentials
python media_review.py --whoami
python media_review.py --review 1 4 "Enjoyed it"
The CLI identifies the terminal automatically. In Windows Terminal it uses
WT_SESSION (unique per tab/window); otherwise it walks the Windows process
parent chain to find the persistent PowerShell process. You do not need to set
MEDIA_REVIEW_TERMINAL_ID manually.

A terminal can have only one logged-in user at a time. If Alice is already
logged in and Bob runs --login in that same terminal, the CLI refuses to
replace Alice's session and instructs Bob to open another terminal. To switch
users in the same terminal, Alice must first run --logout.
3. Media and reviews
List, search, and show reviews:
python media_review.py --list
python media_review.py --list --limit 5
python media_review.py --search "inter" --format json
python media_review.py --show-reviews 1
Add media (login required):
python media_review.py --add-media movie "Interstellar" "Sci-Fi" "Space exploration"
python media_review.py --add-media movie "Inception" "Sci-Fi" "A thief enters people's dreams to steal secrets."
python media_review.py --add-media web_show "Dark" "Thriller" "Time mystery"
python media_review.py --add-media web_show "Stranger Things" "Sci-Fi" "A group of friends discover supernatural mysteries."
python media_review.py --add-media song "Perfect" "Romance" "A romantic song about finding true love."
python media_review.py --add-media song "Bohemian Rhapsody" "Rock" "Classic rock"
Submit one review:
python media_review.py --review 1 5 "Excellent story and visuals"
Every review submission is stored as a new, append-only review record. If the
same user submits another review for the same media ID, the earlier review is
preserved and the new review is appended with a new review ID. This supports
multiple submissions from separate CLI terminals and concurrent CSV workers.
4. Bulk review CSV
Bulk import supports three CSV formats.
Review media already in the database
media_id,rating,comment
1,5,"Mind-blowing movie"
1,4,"A second review for the same media"
2,4,"Great series"
Repeated media IDs are valid. Each row creates a separate review; rows are not
rejected or used to overwrite an earlier review.


Create media automatically when it does not exist, then review it
title,media_type,genre,description,rating,comment
Arrival,movie,Sci-Fi,First contact story,4.5,"Thoughtful film"
Dark,web_show,Thriller,Time mystery,5,"Excellent series"
Shape of You,song,Pop,Popular song,4,"Catchy track"
Supply a media ID and create it if missing
media_id,title,media_type,genre,description,rating,comment
700,Arrival,movie,Sci-Fi,First contact story,4.5,"Thoughtful film"
700,Arrival,movie,Sci-Fi,First contact story,5,"Second opinion"
If the supplied media ID already exists, it is reused. If it does not exist,
the media row is created with that ID. Every CSV row still creates a new review.

Run imports:
python media_review.py --bulk-review .\reviews.csv --workers 5
The maximum worker count is 32. Each worker uses its own SQLite connection.
SQLite serializes write transactions safely; WAL mode improves reader/writer
coexistence. Worker threads process independent CSV rows concurrently, and
results are printed in original CSV row order. A media item can remain created
if its corresponding review later fails validation or persistence.

New reviews create new notifications for users who favourited the media.
Notification history is append-only and displayed oldest-first, so each new
notification appears at the end. Reading a notification does not delete it or
allow a later review to overwrite it.
5. Other commands
python media_review.py --top-rated --limit 10
python media_review.py --recommend --limit 10
python media_review.py --favorite 1
python media_review.py --notification 1
python media_review.py --notification-history

6. Architecture
CLI (argparse)
   |
   +-- Session / Auth
   |      +-- AuthService
   |      +-- SessionRepository --> SQLite sessions
   |
   +-- Services
   |      +-- ReviewService
   |             +-- ReviewRepository
   |             +-- MediaRepository --> MediaFactory
   |             +-- Observer --> ReviewNotifier --> NotificationRepository
   |             +-- Cache interface --> Redis or TTL memory cache
   |
   +-- SQLite repositories
          +-- UserRepository
          +-- MediaRepository
          +-- ReviewRepository
          +-- NotificationRepository
          +-- SessionRepository
The Observer is in-process; Redis Pub/Sub is not used. Redis is only a cache
backend. SQLite remains the persistent source of truth.
7. Tests
python -m pytest -v
Redis integration tests require a running Redis instance and REDIS_TEST_URL.
To run the non-Redis tests:
python -m pytest -v --ignore=tests/test_redis_integration.py
To run Redis integration tests:
$env:REDIS_TEST_URL = "redis://localhost:6379/0"
python -m pytest tests/test_redis_integration.py -v -rs
8. Important limitations and security notes
- SQLite is suitable for this learning project and modest workloads. For heavy
  concurrent writes or multiple application hosts, consider PostgreSQL.
- The session lookup uses the database as the revocation source of truth.
- Terminal identity is detected automatically using Windows Terminal's
  WT_SESSION or the persistent PowerShell process ID.
- One terminal can hold one active user session. Open another terminal to
  sign in as a different user without disturbing the current session.
- The current review schema stores one current review per user/media pair;
  it does not keep a historical version of every edit.
- --logout-all revokes database sessions, but local context files in other
  terminals may remain until those terminals next attempt a protected command.
- Keep .env, .sessions/, and database files out of Git.

TEST REDIS RUNNING
if ($env:REDIS_URL) {                  
>>     Write-Host "Redis test URL configured"            
>> } else {                                              
>>     Write-Host "Redis test URL missing"               
>> }

docker exec -it media-review-redis redis-cli -a MediaReviewRedisLocal2026 ping 