
from media_review.database.connection import get_connection

with get_connection() as conn:

    print("\n========== ALL MEDIA ==========")

    media_rows = conn.execute("""
        SELECT id, title, genre
        FROM media
        ORDER BY id
    """).fetchall()

    for row in media_rows:
        print(dict(row))

    print("\n========== ALL REVIEWS ==========")

    review_rows = conn.execute("""
        SELECT
            r.id,
            u.username,
            r.user_id,
            r.media_id,
            m.title,
            m.genre,
            r.rating
        FROM reviews r
        JOIN users u ON u.id = r.user_id
        JOIN media m ON m.id = r.media_id
        ORDER BY r.user_id, r.media_id
    """).fetchall()

    for row in review_rows:
        print(dict(row))

    print("\n========== ALICE'S REVIEWED MEDIA ==========")

    alice_rows = conn.execute("""
        SELECT m.id, m.title, m.genre, r.rating
        FROM reviews r
        JOIN users u ON u.id = r.user_id
        JOIN media m ON m.id = r.media_id
        WHERE u.username = ?
        ORDER BY m.id
    """, ("alice",)).fetchall()

    for row in alice_rows:
        print(dict(row))
