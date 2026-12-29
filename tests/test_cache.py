
import time
import pytest

from media_review.cache.memory_cache import TTLMemoryCache
from media_review.cache.factory import build_cache
from media_review.config import settings


def test_memory_cache_set_get():
    cache = TTLMemoryCache()

    cache.set("movie:1", {"title": "Inception"}, 60)

    assert cache.get("movie:1") == {
        "title": "Inception"
    }


def test_memory_cache_missing_key():
    cache = TTLMemoryCache()

    assert cache.get("missing") is None


def test_memory_cache_expiration():
    cache = TTLMemoryCache()

    cache.set("temporary", "hello", 1)

    time.sleep(1.1)

    assert cache.get("temporary") is None


def test_memory_cache_delete():
    cache = TTLMemoryCache()

    cache.set("key", "value", 60)
    cache.delete("key")

    assert cache.get("key") is None


def test_memory_cache_clear():
    cache = TTLMemoryCache()

    cache.set("a", 1, 60)
    cache.set("b", 2, 60)

    cache.clear()

    assert cache.get("a") is None
    assert cache.get("b") is None


def test_cache_factory_memory_backend(app_env):
    settings.cache_backend = "memory"

    cache = build_cache()

    assert isinstance(cache, TTLMemoryCache)


def test_redis_factory_fallback(monkeypatch, app_env):
    from media_review.cache import factory

    monkeypatch.setattr(settings, "cache_backend", "redis")

    def unavailable(*args, **kwargs):
        raise ConnectionError("Redis unavailable")

    monkeypatch.setattr(
        factory, "RedisCache", unavailable
    )

    cache = factory.build_cache()

    assert isinstance(cache, TTLMemoryCache)
