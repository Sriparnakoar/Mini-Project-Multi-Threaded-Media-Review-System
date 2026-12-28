from media_review.database.connection import get_connection

class NotificationRepository:
    def notify_favoriters(
            self,
            media_id,
            review_id,
            reviewer_id,
            media_title,
            reviewer_username,
            rating,
            comment
        ):
            message = (
                f"New review on your favorite: {media_title}\n"
                f"Posted by: {reviewer_username}\n"
                f"Rating: {rating}/5\n"
                f"Review: {comment}"
            )

            with get_connection() as conn:
                conn.execute("""
                    INSERT OR IGNORE INTO notifications
                        (recipient_user_id, media_id, review_id, message)
                    SELECT user_id, ?, ?, ?
                    FROM favorites
                    WHERE media_id = ?
                    AND user_id <> ?
                """, (
                    media_id,
                    review_id,
                    message,
                    media_id,
                    reviewer_id
                ))

    def list_for_user(self, user_id, media_id=None):
        with get_connection() as conn:
            if media_id is None:
                rows = conn.execute("""SELECT n.*,m.title FROM notifications n JOIN media m ON m.id=n.media_id
                    WHERE recipient_user_id=? ORDER BY n.created_at DESC,n.id DESC""", (user_id,)).fetchall()
            else:
                rows = conn.execute("""SELECT n.*,m.title FROM notifications n JOIN media m ON m.id=n.media_id
                    WHERE recipient_user_id=? AND n.media_id=? ORDER BY n.created_at DESC,n.id DESC""",
                    (user_id, media_id)).fetchall()
            return [dict(r) for r in rows]

    def mark_read(self, user_id, notification_ids):
        if not notification_ids:
            return
        placeholders = ",".join("?" for _ in notification_ids)
        with get_connection() as conn:
            conn.execute(f"UPDATE notifications SET is_read=1 WHERE recipient_user_id=? AND id IN ({placeholders})",
                         [user_id, *notification_ids])
