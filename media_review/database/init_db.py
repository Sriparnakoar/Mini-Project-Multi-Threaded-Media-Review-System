

from pathlib import Path
from media_review.database.connection import get_connection


def _migrate_reviews_to_append_only(conn):
    """Remove the legacy UNIQUE(user_id, media_id) constraint safely."""
    unique_pair_exists = False
    for index in conn.execute("PRAGMA index_list(reviews)").fetchall():
        if not index["unique"]:
            continue
        columns = [row["name"] for row in conn.execute(
            f"PRAGMA index_info('{index['name']}')"
        ).fetchall()]
        if columns == ["user_id", "media_id"]:
            unique_pair_exists = True
            break
    if not unique_pair_exists:
        return
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("""CREATE TABLE reviews_new (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        media_id INTEGER NOT NULL REFERENCES media(id) ON DELETE CASCADE,
        rating REAL NOT NULL CHECK(rating >= 0 AND rating <= 5),
        comment TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )""")
    conn.execute("""INSERT INTO reviews_new
        (id, user_id, media_id, rating, comment, created_at, updated_at)
        SELECT id, user_id, media_id, rating, comment, created_at, updated_at
        FROM reviews""")
    conn.execute("DROP TABLE reviews")
    conn.execute("ALTER TABLE reviews_new RENAME TO reviews")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_media ON reviews(media_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_user ON reviews(user_id)")
    conn.execute("PRAGMA foreign_keys = ON")


def initialize_database():
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with get_connection() as conn:
        # WAL improves reader/writer coexistence for concurrent CLI processes.
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(schema)
        _migrate_reviews_to_append_only(conn)
