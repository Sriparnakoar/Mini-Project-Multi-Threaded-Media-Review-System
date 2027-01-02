from media_review.database.connection import get_connection

class UserRepository:
    def create(self, username, email, password_hash):
        with get_connection() as conn:
            cur = conn.execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                               (username, email, password_hash))
            return cur.lastrowid

    def by_login(self, login):
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE OR email=? COLLATE NOCASE",
                               (login, login)).fetchone()
            return dict(row) if row else None

    def by_id(self, user_id):
        with get_connection() as conn:
            row = conn.execute("SELECT id,username,email,created_at FROM users WHERE id=?", (user_id,)).fetchone()
            return dict(row) if row else None
