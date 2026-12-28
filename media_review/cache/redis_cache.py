import json
import logging
from media_review.cache.base import Cache

logger = logging.getLogger(__name__)

class RedisCache(Cache):
    """Redis-backed JSON cache. Redis errors degrade to cache misses, never app failure."""
    def __init__(self, url, key_prefix="media-review:"):
        import redis
        self.client = redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=2,
                                           socket_timeout=2, health_check_interval=30)
        self.prefix = key_prefix
        self.client.ping()

    def get(self, key):
        try:
            raw = self.client.get(self.prefix + key)
            return json.loads(raw) if raw is not None else None
        except Exception:
            logger.exception("Redis GET failed; treating as cache miss")
            return None

    def set(self, key, value, ttl):
        try:
            self.client.setex(self.prefix + key, ttl, json.dumps(value))
        except Exception:
            logger.exception("Redis SET failed")

    def delete(self, key):
        try:
            self.client.delete(self.prefix + key)
        except Exception:
            logger.exception("Redis DELETE failed")
