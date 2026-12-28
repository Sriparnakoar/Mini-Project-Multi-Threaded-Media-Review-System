import logging
from media_review.cache.memory_cache import TTLMemoryCache
from media_review.cache.redis_cache import RedisCache
from media_review.config import settings

logger = logging.getLogger(__name__)

def build_cache():
    if settings.cache_backend == "redis":
        try:
            cache = RedisCache(settings.redis_url, settings.redis_key_prefix)
            logger.info("Connected to Redis cache")
            return cache
        except Exception:
            logger.exception("Redis unavailable; falling back to process-local TTL cache")
    return TTLMemoryCache()
