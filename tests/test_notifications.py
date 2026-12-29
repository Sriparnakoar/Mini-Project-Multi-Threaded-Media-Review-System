
from media_review.database.connection import get_connection
from media_review.repositories.notification_repository import (
    NotificationRepository
)
from media_review.services.review_service import ReviewService
from media_review.cache.memory_cache import TTLMemoryCache


def test_favorite_notification(
    app_env, user, second_user, media
):
    # user is the person who favorites the media.
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO favorites(user_id, media_id) VALUES(?, ?)",
            (user, media)
        )

    # second_user writes the review.
    service = ReviewService(cache=TTLMemoryCache())

    service.add_review(
        second_user, media, 5, "Wonderful movie"
    )

    notifications = NotificationRepository().list_for_user(
        user, media
    )

    assert len(notifications) == 1
    assert "Interstellar" in notifications[0]["message"]


def test_reviewer_does_not_notify_themselves(
    app_env, user, media
):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO favorites(user_id, media_id) VALUES(?, ?)",
            (user, media)
        )

    ReviewService(cache=TTLMemoryCache()).add_review(
        user, media, 5, "My own review"
    )

    notifications = NotificationRepository().list_for_user(
        user, media
    )

    assert len(notifications) == 0


def test_review_update_reactivates_notification(
    app_env, user, second_user, media
):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO favorites(user_id, media_id) VALUES(?, ?)",
            (user, media)
        )

    service = ReviewService(cache=TTLMemoryCache())
    repository = NotificationRepository()

    service.add_review(
        second_user, media, 3, "Original review"
    )

    notifications = repository.list_for_user(user, media)

    assert len(notifications) == 1

    notification_id = notifications[0]["id"]

    repository.mark_read(user, [notification_id])

    assert repository.list_for_user(user, media) == []

    service.add_review(
        second_user, media, 5, "Updated review"
    )

    notifications = repository.list_for_user(user, media)

    assert len(notifications) == 1
    assert notifications[0]["is_read"] == 0
    assert "Updated review" in notifications[0]["message"]


def test_mark_read_only_for_owner(
    app_env, user, second_user, media
):
    repository = NotificationRepository()

    # Step 1: User favorites the media.
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO favorites(user_id, media_id) VALUES(?, ?)",
            (user, media)
        )

    # Step 2: Another user writes a review.
    # This creates a valid review and triggers a notification.
    service = ReviewService(cache=TTLMemoryCache())

    service.add_review(
        second_user,
        media,
        5,
        "Test notification"
    )

    # Step 3: Fetch the notification belonging to the first user.
    notifications = repository.list_for_user(user, media)

    assert len(notifications) == 1

    notification_id = notifications[0]["id"]

    # Step 4: The second user tries to mark the first user's
    # notification as read.
    repository.mark_read(
        second_user,
        [notification_id]
    )

    # Step 5: Verify that the notification remains unread.
    with get_connection() as conn:
        row = conn.execute(
            "SELECT is_read FROM notifications WHERE id=?",
            (notification_id,)
        ).fetchone()

    assert row["is_read"] == 0
