
import pytest

from media_review.config import settings
from media_review.database.init_db import initialize_database
from media_review.repositories.user_repository import UserRepository
from media_review.repositories.media_repository import MediaRepository
from media_review.cache.memory_cache import TTLMemoryCache


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """Create an isolated database and test configuration."""

    monkeypatch.setattr(
        settings, "database_path", str(tmp_path / "test.db")
    )
    monkeypatch.setattr(
        settings, "jwt_secret",
        "test-secret-for-pytest-only-2026"
    )
    monkeypatch.setattr(settings, "jwt_algorithm", "HS256")
    monkeypatch.setattr(settings, "jwt_expiry_minutes", 60)
    monkeypatch.setattr(settings, "cache_backend", "memory")
    monkeypatch.setattr(settings, "cache_ttl_seconds", 120)

    initialize_database()

    return settings


@pytest.fixture
def user(app_env):
    return UserRepository().create(
        "tester",
        "tester@example.com",
        "test-password-hash"
    )


@pytest.fixture
def second_user(app_env):
    return UserRepository().create(
        "seconduser",
        "second@example.com",
        "test-password-hash"
    )


@pytest.fixture
def media(app_env):
    return MediaRepository().add(
        "movie",
        "Interstellar",
        "Sci-Fi",
        "Space exploration"
    )


@pytest.fixture
def cache():
    return TTLMemoryCache()
