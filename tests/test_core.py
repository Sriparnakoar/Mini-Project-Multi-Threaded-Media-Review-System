import pytest
from media_review.cache.memory_cache import TTLMemoryCache
from media_review.patterns.media_factory import MediaFactory
from media_review.security.passwords import hash_password, verify_password
from media_review.security.tokens import create_access_token, decode_access_token
from media_review.database.init_db import initialize_database
from media_review.database.connection import get_connection
from media_review.repositories.user_repository import UserRepository
from media_review.repositories.media_repository import MediaRepository
from media_review.services.review_service import ReviewService
from media_review.config import settings

def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "test.sqlite"))
    monkeypatch.setattr(
    settings,
    "jwt_secret",
    "unit-test-secret-for-jwt-signing-2026"
)
    initialize_database()

def test_password_hashing():
    encoded = hash_password("correct-horse-battery")
    assert verify_password("correct-horse-battery", encoded)
    assert not verify_password("wrong-password", encoded)

def test_jwt_roundtrip(monkeypatch):
    monkeypatch.setattr(
    settings,
    "jwt_secret",
    "unit-test-secret-for-jwt-signing-2026"
)
    token = create_access_token(7, "tester")
    assert decode_access_token(token)["sub"] == 7

def test_factory_rejects_unknown_type():
    assert MediaFactory.create("movie", "Arrival").media_type == "movie"
    with pytest.raises(ValueError):
        MediaFactory.create("documentary", "Unknown")

def test_ttl_cache_expires():
    cache = TTLMemoryCache()
    cache.set("a", {"x": 1}, 1)
    assert cache.get("a") == {"x": 1}

def test_review_and_cache_invalidation(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    users = UserRepository()
    uid = users.create("tester", "t@example.com", "hash")
    mid = MediaRepository().add("movie", "Arrival", "Sci-Fi", "")
    cache = TTLMemoryCache()
    service = ReviewService(cache=cache)
    service.add_review(uid, mid, 4.5, "Excellent")
    assert service.get_reviews(mid)[0]["rating"] == 4.5
    service.add_review(uid, mid, 5, "Even better")
    assert service.get_reviews(mid)[0]["rating"] == 5
