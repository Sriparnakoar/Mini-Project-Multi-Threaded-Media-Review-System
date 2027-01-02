import time

from media_review.database.connection import get_connection


class ReviewRepository:
    """Review persistence. Single reviews update; bulk imports append."""

    def add_or_update(self, user_id, media_id, rating, comment):
        """Update the latest review for this user/media pair, or insert it."""
        for attempt in range(5):
            try:
                with get_connection() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    media = conn.execute(
                        "SELECT title FROM media WHERE id = ?", (media_id,)
                    ).fetchone()
                    if media is None:
                        raise ValueError(f"Media ID {media_id} does not exist.")
                    reviewer = conn.execute(
                        "SELECT username FROM users WHERE id = ?", (user_id,)
                    ).fetchone()
                    if reviewer is None:
                        raise ValueError(f"User ID {user_id} does not exist.")

                    existing = conn.execute(
                        """SELECT id FROM reviews
                           WHERE user_id = ? AND media_id = ?
                           ORDER BY id DESC LIMIT 1""",
                        (user_id, media_id)
                    ).fetchone()

                    if existing:
                        review_id = existing["id"]
                        conn.execute(
                            """UPDATE reviews
                               SET rating = ?, comment = ?, updated_at = CURRENT_TIMESTAMP
                               WHERE id = ?""",
                            (rating, comment, review_id)
                        )
                        was_updated = True
                    else:
                        cursor = conn.execute(
                            """INSERT INTO reviews (user_id, media_id, rating, comment)
                               VALUES (?, ?, ?, ?)""",
                            (user_id, media_id, rating, comment)
                        )
                        review_id = cursor.lastrowid
                        was_updated = False

                    conn.commit()
                    return {
                        "review_id": review_id,
                        "media_title": media["title"],
                        "reviewer_username": reviewer["username"],
                        "rating": rating,
                        "comment": comment,
                        "was_updated": was_updated
                    }
            except Exception as exc:
                if "locked" in str(exc).lower() and attempt < 4:
                    time.sleep(0.1 * (attempt + 1))
                    continue
                raise

    def add_new(self, user_id, media_id, rating, comment):
        """Always insert a new review; used by bulk review imports."""
        for attempt in range(5):
            try:
                with get_connection() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    media = conn.execute(
                        "SELECT title FROM media WHERE id = ?", (media_id,)
                    ).fetchone()
                    if media is None:
                        raise ValueError(f"Media ID {media_id} does not exist.")
                    reviewer = conn.execute(
                        "SELECT username FROM users WHERE id = ?", (user_id,)
                    ).fetchone()
                    if reviewer is None:
                        raise ValueError(f"User ID {user_id} does not exist.")
                    cursor = conn.execute(
                        """INSERT INTO reviews (user_id, media_id, rating, comment)
                           VALUES (?, ?, ?, ?)""",
                        (user_id, media_id, rating, comment)
                    )
                    review_id = cursor.lastrowid
                    conn.commit()
                    return {
                        "review_id": review_id,
                        "media_title": media["title"],
                        "reviewer_username": reviewer["username"],
                        "rating": rating,
                        "comment": comment,
                        "was_updated": False
                    }
            except Exception as exc:
                if "locked" in str(exc).lower() and attempt < 4:
                    time.sleep(0.1 * (attempt + 1))
                    continue
                raise

    def reviews_for_media(self, media_id):
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    r.id,
                    r.user_id,
                    u.username,
                    r.media_id,
                    r.rating,
                    r.comment,
                    r.created_at,
                    r.updated_at
                FROM reviews r
                JOIN users u ON u.id = r.user_id
                WHERE r.media_id = ?
                ORDER BY r.id DESC
            """, (media_id,)).fetchall()

            return [dict(row) for row in rows]
    # def reviews_for_media(self, media_id):
    #     with get_connection() as conn:
    #         rows = conn.execute("""SELECT r.id, r.user_id, u.username,
    #                 r.media_id, r.rating, r.comment, r.created_at, r.updated_at
    #             FROM reviews r JOIN users u ON u.id = r.user_id
    #             WHERE r.media_id = ? ORDER BY r.id ASC""", (media_id,)).fetchall()
    #         return [dict(row) for row in rows]

    def top_rated(self, limit=10):
        with get_connection() as conn:
            rows = conn.execute("""SELECT m.id, m.title, m.media_type, m.genre,
                    ROUND(AVG(r.rating), 2) AS average_rating,
                    COUNT(r.id) AS review_count
                FROM media m JOIN reviews r ON r.media_id = m.id
                GROUP BY m.id HAVING COUNT(r.id) > 0
                ORDER BY average_rating DESC, review_count DESC, m.title
                LIMIT ?""", (limit,)).fetchall()
            return [dict(row) for row in rows]

    def recommendations(self, user_id, limit=10):
        """
        Personalized recommendations with fallback.

        1. Never recommend media already reviewed by the user.
        2. Prioritize genres rated 4 or higher.
        3. Include other genres when preferred genres have no matches.
        4. Include media with zero reviews.
        5. Rank reviewed media before unrated media.
        """

        if limit <= 0:
            return []

        with get_connection() as conn:

            rows = conn.execute("""
                SELECT
                    m.id,
                    m.title,
                    m.media_type,
                    m.genre,

                    ROUND(AVG(r.rating), 2)
                        AS average_rating,

                    COUNT(r.id)
                        AS review_count

                FROM media m

                LEFT JOIN reviews r
                    ON r.media_id = m.id

                WHERE NOT EXISTS (

                    SELECT 1
                    FROM reviews ur

                    WHERE ur.user_id = ?
                    AND ur.media_id = m.id

                )

                GROUP BY
                    m.id,
                    m.title,
                    m.media_type,
                    m.genre

                ORDER BY

                    -- First prioritize user's preferred genres.
                    CASE WHEN EXISTS (

                        SELECT 1

                        FROM reviews ur

                        JOIN media m2
                            ON m2.id = ur.media_id

                        WHERE ur.user_id = ?
                        AND ur.rating >= 4

                        AND TRIM(m2.genre) <> ''

                        AND LOWER(TRIM(m2.genre))
                            = LOWER(TRIM(m.genre))

                    )
                    THEN 0 ELSE 1 END,

                    -- Then prioritize media with existing ratings.
                    CASE
                        WHEN COUNT(r.id) > 0 THEN 0
                        ELSE 1
                    END,

                    average_rating DESC,
                    review_count DESC,
                    m.title ASC

                LIMIT ?

            """, (user_id, user_id, limit)).fetchall()

            return [dict(row) for row in rows]
