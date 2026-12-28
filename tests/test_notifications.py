from media_review.database.init_db import initialize_database
from media_review.database.connection import get_connection
from media_review.repositories.user_repository import UserRepository
from media_review.repositories.media_repository import MediaRepository
from media_review.repositories.notification_repository import NotificationRepository
from media_review.services.review_service import ReviewService
from media_review.cache.memory_cache import TTLMemoryCache
from media_review.config import settings

def test_favorite_notification(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "notify.db"))
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-long-enough")
    initialize_database()
    users = UserRepository()
    fan = users.create("fan", "fan@example.com", "hash")
    author = users.create("author", "author@example.com", "hash")
    media_id = MediaRepository().add("song", "Blue Train", "Jazz", "")
    with get_connection() as conn:
        conn.execute("INSERT INTO favorites(user_id,media_id) VALUES(?,?)", (fan, media_id))
    ReviewService(cache=TTLMemoryCache()).add_review(author, media_id, 5, "Wonderful")
    notifications = NotificationRepository().list_for_user(fan, media_id)
    assert len(notifications) == 1
    assert "Blue Train" in notifications[0]["message"]
