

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
        comment,
        event_type
    ):
        """
        Notify users who have favorited the media.

        New reviews create notifications.
        Updated reviews reactivate existing notifications.
        Reviewers do not receive notifications for their own reviews.
        """

        if event_type == "updated":
            message = (
                f"Updated review on your favorite: {media_title}\n"
                f"Updated by: {reviewer_username}\n"
                f"New Rating: {rating}/5\n"
                f"Updated Review: {comment}"
            )
        else:
            message = (
                f"New review on your favorite: {media_title}\n"
                f"Posted by: {reviewer_username}\n"
                f"Rating: {rating}/5\n"
                f"Review: {comment}"
            )

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO notifications (
                    recipient_user_id,
                    media_id,
                    review_id,
                    message,
                    is_read
                )
                SELECT
                    user_id,
                    ?,
                    ?,
                    ?,
                    0
                FROM favorites
                WHERE media_id = ?
                  AND user_id <> ?

                ON CONFLICT(recipient_user_id, review_id)
                DO UPDATE SET
                    message = excluded.message,
                    is_read = 0,
                    created_at = datetime('now')
            """, (
                media_id,
                review_id,
                message,
                media_id,
                reviewer_id
            ))

    def list_for_user(self, user_id, media_id=None):
        """
        Return only unread notifications.

        If media_id is provided, filter notifications
        for that particular media.
        """

        with get_connection() as conn:

            if media_id is None:
                rows = conn.execute("""
                    SELECT
                        n.*,
                        m.title
                    FROM notifications n
                    JOIN media m ON m.id = n.media_id
                    WHERE n.recipient_user_id = ?
                      AND n.is_read = 0
                    ORDER BY n.created_at DESC, n.id DESC
                """, (user_id,)).fetchall()

            else:
                rows = conn.execute("""
                    SELECT
                        n.*,
                        m.title
                    FROM notifications n
                    JOIN media m ON m.id = n.media_id
                    WHERE n.recipient_user_id = ?
                      AND n.is_read = 0
                      AND n.media_id = ?
                    ORDER BY n.created_at DESC, n.id DESC
                """, (user_id, media_id)).fetchall()

            return [dict(row) for row in rows]

    def list_history_for_user(self, user_id):
        """
        Return all notifications, both read and unread.
        """

        with get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    n.*,
                    m.title
                FROM notifications n
                JOIN media m ON m.id = n.media_id
                WHERE n.recipient_user_id = ?
                ORDER BY n.created_at DESC, n.id DESC
            """, (user_id,)).fetchall()

            return [dict(row) for row in rows]

    def mark_read(self, user_id, notification_ids):
        """
        Mark selected notifications as read.

        Only notifications belonging to the current user
        can be marked as read.
        """

        if not notification_ids:
            return

        placeholders = ",".join(
            "?" for _ in notification_ids
        )

        with get_connection() as conn:
            conn.execute(
                f"""
                UPDATE notifications
                SET is_read = 1
                WHERE recipient_user_id = ?
                  AND is_read = 0
                  AND id IN ({placeholders})
                """,
                [user_id, *notification_ids]
            )
