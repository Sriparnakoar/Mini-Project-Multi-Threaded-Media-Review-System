from media_review.database.connection import get_connection


class NotificationRepository:
    """Durable notification history for CLI polling.

    A newly created review adds a notification. Updating the same review
    refreshes its existing notification and makes it unread again.
    """

    def notify_favoriters(
        self,
        media_id,
        review_id,
        reviewer_id,
        media_title,
        reviewer_username,
        rating,
        comment,
        event_type="new",
    ):
        """Notify favorite owners except the reviewer.

        New-review events are idempotent. Updating an existing review refreshes
        its notification, resets it to unread, and updates its timestamp.
        A separate review has a separate review_id and creates a new row.
        """
        message = (
            f"New review on your favorite: {media_title}\n"
            f"Posted by: {reviewer_username}\n"
            f"Rating: {rating}/5\n"
            f"Review: {comment}"
        )
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO notifications (
                       recipient_user_id, media_id, review_id, message, is_read
                   )
                   SELECT user_id, ?, ?, ?, 0
                   FROM favorites
                   WHERE media_id = ? AND user_id <> ?
                   ON CONFLICT(recipient_user_id, review_id) DO UPDATE SET
                       message = excluded.message,
                       is_read = 0,
                       created_at = CURRENT_TIMESTAMP
                   WHERE ? = 'updated'""",
                (
                    media_id, review_id, message, media_id, reviewer_id,
                    event_type,
                ),
            )

    @staticmethod
    def _notification_query():
        return """SELECT n.id, n.recipient_user_id, n.media_id, n.review_id,
                   n.message, n.is_read, n.created_at, m.title,
                   u.username AS reviewer_username, r.rating, r.comment
            FROM notifications n
            JOIN media m ON m.id = n.media_id
            LEFT JOIN reviews r ON r.id = n.review_id
            LEFT JOIN users u ON u.id = r.user_id"""

    def list_for_user(self, user_id, media_id=None):
        """Return unread notifications oldest-first (new entries appear last)."""
        query = self._notification_query() + """
            WHERE n.recipient_user_id = ? AND n.is_read = 0"""
        params = [user_id]
        if media_id is not None:
            query += " AND n.media_id = ?"
            params.append(media_id)
        query += " ORDER BY n.id ASC"
        with get_connection() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def list_history_for_user(self, user_id):
        """Return read and unread notifications in append order."""
        query = self._notification_query() + """
            WHERE n.recipient_user_id = ? ORDER BY n.id ASC"""
        with get_connection() as conn:
            return [dict(row) for row in conn.execute(query, (user_id,)).fetchall()]

    def mark_read(self, user_id, notification_ids):
        """Mark only the specified user's notifications as read."""
        if not notification_ids:
            return 0
        placeholders = ",".join("?" for _ in notification_ids)
        with get_connection() as conn:
            cursor = conn.execute(
                f"""UPDATE notifications SET is_read = 1
                    WHERE recipient_user_id = ? AND is_read = 0
                    AND id IN ({placeholders})""",
                [user_id, *notification_ids],
            )
            return cursor.rowcount
