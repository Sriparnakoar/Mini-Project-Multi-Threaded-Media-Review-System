from media_review.database.connection import get_connection
from media_review.patterns.media_factory import MediaFactory

class MediaRepository:
    def add(self, media_type, title, genre="", description=""):
        item = MediaFactory.create(media_type, title, genre, description)
        with get_connection() as conn:
            cur = conn.execute("INSERT INTO media(title,media_type,genre,description) VALUES(?,?,?,?)",
                               (item.title, item.media_type, item.genre, item.description))
            return cur.lastrowid

    def list_all(self):
        with get_connection() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM media ORDER BY title").fetchall()]

    def search(self, title):
        with get_connection() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM media WHERE title LIKE ? COLLATE NOCASE ORDER BY title", (f"%{title}%",)).fetchall()]

    def exists(self, media_id):
        with get_connection() as conn:
            return conn.execute("SELECT 1 FROM media WHERE id=?", (media_id,)).fetchone() is not None
