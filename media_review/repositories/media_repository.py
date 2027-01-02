
from media_review.database.connection import get_connection
from media_review.patterns.media_factory import MediaFactory

class MediaRepository:
    def add(self, media_type, title, genre="", description=""):
        item = MediaFactory.create(media_type, title, genre, description)
        with get_connection() as conn:
            cur = conn.execute("INSERT INTO media(title,media_type,genre,description) VALUES(?,?,?,?)",
                               (item.title, item.media_type, item.genre, item.description))
            return cur.lastrowid


    def get_or_create(self, media_type, title, genre="", description=""):
        """Return an existing media ID or atomically create the media item."""
        item = MediaFactory.create(media_type, title, genre, description)
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO media(title, media_type, genre, description)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(title, media_type) DO NOTHING""",
                (item.title, item.media_type, item.genre, item.description)
            )
            row = conn.execute(
                """SELECT id FROM media
                   WHERE title = ? COLLATE NOCASE AND media_type = ?""",
                (item.title, item.media_type)
            ).fetchone()
            return row["id"]

    def add_with_id(
        self,
        media_id,
        media_type,
        title,
        genre="",
        description=""
    ):

        item = MediaFactory.create(
            media_type,
            title,
            genre,
            description
        )

        try:
            media_id = int(media_id)
        except (TypeError, ValueError):
            raise ValueError(
                "media_id must be a positive integer."
            )

        if media_id <= 0:
            raise ValueError("media_id must be positive.")

        with get_connection() as conn:

            conn.execute("BEGIN IMMEDIATE")

            existing = conn.execute(
                "SELECT id FROM media WHERE id = ?",
                (media_id,)
            ).fetchone()

            if existing:
                return existing["id"]

            matching = conn.execute(
                """
                SELECT id FROM media
                WHERE title = ? COLLATE NOCASE
                AND media_type = ?
                """,
                (item.title, item.media_type)
            ).fetchone()

            if matching:
                return matching["id"]

            conn.execute(
                """
                INSERT INTO media
                (id, title, media_type, genre, description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    media_id,
                    item.title,
                    item.media_type,
                    item.genre,
                    item.description
                )
            )

            return media_id
    # def add_with_id(self, media_id, media_type, title, genre="", description=""):
    #     """Create media with the CSV-supplied ID, or reuse matching title/type."""
    #     item = MediaFactory.create(media_type, title, genre, description)
    #     media_id = int(media_id)
    #     if media_id <= 0:
    #         raise ValueError("media_id must be positive.")
    #     with get_connection() as conn:
    #         existing = conn.execute(
    #             "SELECT id FROM media WHERE id = ?", (media_id,)
    #         ).fetchone()
    #         if existing:
    #             return existing["id"]

    #         # If the same title/type already exists under another ID, reuse it.
    #         matching = conn.execute(
    #             """SELECT id FROM media
    #                WHERE title = ? COLLATE NOCASE AND media_type = ?""",
    #             (item.title, item.media_type)
    #         ).fetchone()
    #         if matching:
    #             return matching["id"]

    #         conn.execute(
    #             """INSERT INTO media(id, title, media_type, genre, description)
    #                VALUES (?, ?, ?, ?, ?)""",
    #             (media_id, item.title, item.media_type, item.genre, item.description)
    #         )
    #         return media_id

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
