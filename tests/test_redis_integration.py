
import os
import time
import uuid

import pytest
redis = pytest.importorskip("redis", reason="Install requirements.txt for Redis integration tests")

from media_review.cache.redis_cache import RedisCache


@pytest.fixture
def redis_cache():
    url = os.getenv("REDIS_TEST_URL") or os.getenv("REDIS_URL")

    if not url:
        pytest.skip("Set REDIS_TEST_URL (or REDIS_URL) to run Redis integration tests")

    try:
        client = redis.Redis.from_url(
            url,
            socket_connect_timeout=2,
            socket_timeout=2
        )
        client.ping()
    except redis.RedisError:
        pytest.skip("Redis test server is unavailable")

    prefix = f"pytest:{uuid.uuid4().hex}:"

    cache = RedisCache(url, prefix)

    yield cache

    # Remove only keys created by this test.
    for key in cache.client.scan_iter(
        match=f"{prefix}*"
    ):
        cache.client.delete(key)

    cache.client.close()


def test_redis_connection(redis_cache):
    assert redis_cache.client.ping() is True


def test_redis_set_and_get(redis_cache):
    redis_cache.set(
        "test:movie",
        {"title": "Inception", "rating": 5},
        60
    )

    result = redis_cache.get("test:movie")

    assert result["title"] == "Inception"
    assert result["rating"] == 5


def test_redis_missing_key(redis_cache):
    assert redis_cache.get("missing:key") is None


def test_redis_ttl_expiration(redis_cache):
    redis_cache.set("temporary:key", "hello", 2)

    assert redis_cache.get("temporary:key") == "hello"

    time.sleep(2.2)

    assert redis_cache.get("temporary:key") is None


def test_redis_delete(redis_cache):
    redis_cache.set("delete:key", {"value": 100}, 60)

    assert redis_cache.get("delete:key") is not None

    redis_cache.delete("delete:key")

    assert redis_cache.get("delete:key") is None


def test_redis_json_serialization(redis_cache):
    original = {
        "id": 10,
        "ratings": [4, 5, 3],
        "active": True
    }

    redis_cache.set("json:key", original, 60)

    assert redis_cache.get("json:key") == original
