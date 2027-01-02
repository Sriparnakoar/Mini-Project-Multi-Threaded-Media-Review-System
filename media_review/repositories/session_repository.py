import hashlib
from datetime import datetime, timezone

from media_review.database.connection import get_connection


def hash_session_id(session_id):
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


class SessionRepository:
    def create(self, session_id, user_id, expires_at):
        with get_connection() as conn:
            cur = conn.execute(
                """INSERT INTO sessions(session_id_hash, user_id, expires_at)
                   VALUES (?, ?, ?)""",
                (hash_session_id(session_id), user_id, expires_at)
            )
            return cur.lastrowid

    def get_active(self, session_id):
        with get_connection() as conn:
            row = conn.execute(
                """SELECT id, user_id, expires_at
                   FROM sessions
                   WHERE session_id_hash = ? AND is_active = 1""",
                (hash_session_id(session_id),)
            ).fetchone()
            if not row:
                return None

            expires = datetime.fromisoformat(row["expires_at"])
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)

            if expires <= datetime.now(timezone.utc):
                conn.execute(
                    """UPDATE sessions
                       SET is_active = 0, revoked_at = datetime('now')
                       WHERE id = ?""",
                    (row["id"],)
                )
                return None

            conn.execute(
                "UPDATE sessions SET last_accessed_at = datetime('now') WHERE id = ?",
                (row["id"],)
            )
            return dict(row)

    def revoke(self, session_id):
        with get_connection() as conn:
            cur = conn.execute(
                """UPDATE sessions
                   SET is_active = 0, revoked_at = datetime('now')
                   WHERE session_id_hash = ? AND is_active = 1""",
                (hash_session_id(session_id),)
            )
            return cur.rowcount > 0

    def revoke_all(self, user_id):
        with get_connection() as conn:
            cur = conn.execute(
                """UPDATE sessions
                   SET is_active = 0, revoked_at = datetime('now')
                   WHERE user_id = ? AND is_active = 1""",
                (user_id,)
            )
            return cur.rowcount

    def list_active(self, user_id):
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT id, created_at, expires_at, last_accessed_at
                   FROM sessions
                   WHERE user_id = ? AND is_active = 1
                     AND expires_at > datetime('now')
                   ORDER BY created_at DESC""",
                (user_id,)
            ).fetchall()
            return [dict(row) for row in rows]
