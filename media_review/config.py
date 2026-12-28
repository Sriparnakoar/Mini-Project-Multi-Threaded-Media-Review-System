import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    database_path: str = os.getenv("DATABASE_PATH", "data/media_review.db")
    jwt_secret: str = os.getenv("JWT_SECRET", "")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expiry_minutes: int = int(os.getenv("JWT_EXPIRY_MINUTES", "60"))
    cache_backend: str = os.getenv("CACHE_BACKEND", "memory").lower()
    cache_ttl_seconds: int = int(os.getenv("CACHE_TTL_SECONDS", "120"))
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_key_prefix: str = os.getenv("REDIS_KEY_PREFIX", "media-review:")

    def validate(self):
        if not self.jwt_secret or self.jwt_secret.startswith("replace-with-"):
            raise RuntimeError("Set a strong JWT_SECRET in .env before running the application.")
        if self.jwt_algorithm != "HS256":
            raise RuntimeError("This implementation currently supports HS256 only.")
        if self.jwt_expiry_minutes <= 0 or self.cache_ttl_seconds <= 0:
            raise RuntimeError("JWT expiry and cache TTL must be positive.")
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)

settings = Settings()
