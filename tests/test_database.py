
import sqlite3

from media_review.database.connection import get_connection
from media_review.database.init_db import initialize_database
from media_review.repositories.user_repository import UserRepository
from media_review.repositories.media_repository import MediaRepository


def test_database_initialization(app_env):
    with get_connection() as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()

    names = [row["name"] for row in tables]

    assert "users" in names
    assert "media" in names
    assert "reviews" in names
    assert "favorites" in names
    assert "notifications" in names


def test_database_connection(app_env):
    with get_connection() as conn:
        result = conn.execute("SELECT 1").fetchone()

    assert result[0] == 1


def test_foreign_keys_enabled(app_env):
    with get_connection() as conn:
        enabled = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

    assert enabled == 1


def test_user_creation(app_env):
    user_id = UserRepository().create(
        "bob",
        "bob@example.com",
        "hashed-password"
    )

    assert user_id > 0


def test_media_creation(app_env):
    media_id = MediaRepository().add(
        "movie",
        "Inception",
        "Sci-Fi",
        "Dreams"
    )

    assert media_id > 0
    assert MediaRepository().exists(media_id)


def test_database_rollback(app_env):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users(username,email,password_hash) "
            "VALUES(?,?,?)",
            ("rollback", "rollback@example.com", "hash")
        )

    # The context manager commits successful operations.
    # This separate test checks rollback on exceptions.
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users(username,email,password_hash) "
                "VALUES(?,?,?)",
                ("failed", "failed@example.com", "hash")
            )
            raise RuntimeError("Simulated failure")
    except RuntimeError:
        pass

    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE username='failed'"
        ).fetchone()

    assert row is None
