
import time

from media_review.database.connection import get_connection


class ReviewRepository:

    def add_or_update(self, user_id, media_id, rating, comment):
        # SQLite allows only one writer at a time.
        for attempt in range(4):
            try:
                with get_connection() as conn:
                    conn.execute("BEGIN IMMEDIATE")

                    # 1. Check whether the media exists.
                    media = conn.execute(
                        "SELECT title FROM media WHERE id=?",
                        (media_id,)
                    ).fetchone()

                    if not media:
                        raise ValueError(
                            f"Media ID {media_id} does not exist."
                        )

                    # 2. Check whether this review already exists.
                    existing = conn.execute("""
                        SELECT id
                        FROM reviews
                        WHERE user_id=? AND media_id=?
                    """, (user_id, media_id)).fetchone()

                    was_updated = existing is not None

                    # 3. Insert or update the review.
                    conn.execute("""
                        INSERT INTO reviews
                            (user_id, media_id, rating, comment)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(user_id, media_id)
                        DO UPDATE SET
                            rating = excluded.rating,
                            comment = excluded.comment,
                            updated_at = datetime('now')
                    """, (user_id, media_id, rating, comment))

                    # 4. Retrieve the review ID.
                    row = conn.execute("""
                        SELECT id
                        FROM reviews
                        WHERE user_id=? AND media_id=?
                    """, (user_id, media_id)).fetchone()

                    # 5. Retrieve the reviewer's username.
                    reviewer = conn.execute("""
                        SELECT username
                        FROM users
                        WHERE id=?
                    """, (user_id,)).fetchone()

                    # 6. Commit the transaction.
                    conn.commit()

                    # 7. Return review information.
                    return {
                        "review_id": row["id"],
                        "media_title": media["title"],
                        "reviewer_username": reviewer["username"],
                        "rating": rating,
                        "comment": comment,
                        "was_updated": was_updated
                    }

            except Exception as exc:
                if "locked" in str(exc).lower() and attempt < 3:
                    time.sleep(0.15 * (attempt + 1))
                    continue

                raise

    # def add_or_update(self, user_id, media_id, rating, comment):
    #     # SQLite allows only one writer at a time.
    #     for attempt in range(4):
    #         try:
    #             with get_connection() as conn:
    #                 conn.execute("BEGIN IMMEDIATE")

    #                 # 1. Check whether the media exists.
    #                 media = conn.execute(
    #                     "SELECT title FROM media WHERE id=?",
    #                     (media_id,)
    #                 ).fetchone()

    #                 if not media:
    #                     raise ValueError(
    #                         f"Media ID {media_id} does not exist."
    #                     )

    #                 # 2. Insert a new review or update an existing review.
    #                 conn.execute("""
    #                     INSERT INTO reviews
    #                         (user_id, media_id, rating, comment)
    #                     VALUES (?, ?, ?, ?)
    #                     ON CONFLICT(user_id, media_id)
    #                     DO UPDATE SET
    #                         rating = excluded.rating,
    #                         comment = excluded.comment,
    #                         updated_at = datetime('now')
    #                 """, (user_id, media_id, rating, comment))

    #                 # 3. Retrieve the review ID.
    #                 row = conn.execute("""
    #                     SELECT id
    #                     FROM reviews
    #                     WHERE user_id=? AND media_id=?
    #                 """, (user_id, media_id)).fetchone()

    #                 # 4. Retrieve the reviewer's username.
    #                 reviewer = conn.execute("""
    #                     SELECT username
    #                     FROM users
    #                     WHERE id=?
    #                 """, (user_id,)).fetchone()

    #                 # 5. Commit the transaction.
    #                 conn.commit()

    #                 # 6. Return review information to ReviewService.
    #                 return {
    #                     "review_id": row["id"],
    #                     "media_title": media["title"],
    #                     "reviewer_username": reviewer["username"],
    #                     "rating": rating,
    #                     "comment": comment
    #                 }

    #         except Exception as exc:
    #             if "locked" in str(exc).lower() and attempt < 3:
    #                 time.sleep(0.15 * (attempt + 1))
    #                 continue

    #             raise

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
                WHERE r.media_id=?
                ORDER BY r.created_at DESC, r.id DESC
            """, (media_id,)).fetchall()

            return [dict(row) for row in rows]

    def top_rated(self, limit=10):
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    m.id,
                    m.title,
                    m.media_type,
                    m.genre,
                    ROUND(AVG(r.rating), 2) AS average_rating,
                    COUNT(r.id) AS review_count
                FROM media m
                JOIN reviews r ON r.media_id = m.id
                GROUP BY m.id
                HAVING COUNT(r.id) > 0
                ORDER BY
                    average_rating DESC,
                    review_count DESC,
                    m.title
                LIMIT ?
            """, (limit,)).fetchall()

            return [dict(row) for row in rows]

    def recommendations(self, user_id, limit=10):
        """
        Recommend media that the user has not reviewed.

        Rules:
        1. Find genres the user rated 4 or higher.
        2. Recommend unseen media from those genres.
        3. If the user has no positive ratings, allow all genres.
        4. Include media even when nobody has reviewed it.
        5. Rank reviewed media before unrated media.
        """

        with get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    m.id,
                    m.title,
                    m.media_type,
                    m.genre,
                    ROUND(AVG(r.rating), 2) AS average_rating,
                    COUNT(r.id) AS review_count

                FROM media m

                -- LEFT JOIN includes media with zero reviews.
                LEFT JOIN reviews r
                    ON r.media_id = m.id

                WHERE

                    -- Exclude media already reviewed by this user.
                    NOT EXISTS (
                        SELECT 1
                        FROM reviews ur
                        WHERE ur.user_id = ?
                          AND ur.media_id = m.id
                    )

                    AND

                    (
                        -- Match the user's positively rated genres.
                        m.genre IN (
                            SELECT DISTINCT m2.genre
                            FROM reviews ur
                            JOIN media m2
                                ON m2.id = ur.media_id
                            WHERE ur.user_id = ?
                              AND ur.rating >= 4
                              AND m2.genre <> ''
                        )

                        OR

                        -- If the user has no positive ratings,
                        -- allow recommendations from any genre.
                        NOT EXISTS (
                            SELECT 1
                            FROM reviews
                            WHERE user_id = ?
                              AND rating >= 4
                        )
                    )

                GROUP BY
                    m.id,
                    m.title,
                    m.media_type,
                    m.genre

                -- Reviewed media first; unrated media afterwards.
                ORDER BY
                    CASE
                        WHEN COUNT(r.id) = 0 THEN 1
                        ELSE 0
                    END ASC,

                    average_rating DESC,
                    review_count DESC,
                    m.title ASC

                LIMIT ?

            """, (user_id, user_id, user_id, limit)).fetchall()

            return [dict(row) for row in rows]
