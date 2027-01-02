
import json
import logging

from media_review.cache.base import Cache
import redis
logger = logging.getLogger("media_review.cache")


class RedisCache(Cache):
    """Redis JSON cache with visible hit/miss logs and graceful failures."""

    def __init__(self, url, key_prefix="media-review:"):
        
        self.client = redis.Redis.from_url(
            url, decode_responses=True, socket_connect_timeout=2,
            socket_timeout=2, health_check_interval=30
        )
        self.prefix = key_prefix
        self.client.ping()
        logger.info("Redis connected successfully (prefix=%s)", self.prefix)

    def get(self, key):
        try:
            raw = self.client.get(self.prefix + key)
            if raw is None:
                logger.info("CACHE MISS | backend=redis | key=%s", key)
                return None
            logger.info("CACHE HIT  | backend=redis | key=%s", key)
            return json.loads(raw)
        except Exception:
            logger.exception("Redis GET failed; treating as cache miss | key=%s", key)
            return None

    def set(self, key, value, ttl):
        try:
            self.client.setex(self.prefix + key, max(1, int(ttl)), json.dumps(value))
            logger.info("CACHE SET  | backend=redis | key=%s | ttl=%ss", key, ttl)
        except Exception:
            logger.exception("Redis SET failed | key=%s", key)

    def delete(self, key):
        try:
            self.client.delete(self.prefix + key)
            logger.info("CACHE DELETE | backend=redis | key=%s", key)
        except Exception:
            logger.exception("Redis DELETE failed | key=%s", key)
