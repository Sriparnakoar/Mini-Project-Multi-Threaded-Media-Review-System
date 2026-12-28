from datetime import datetime, timedelta, timezone
import jwt
from media_review.config import settings

def create_access_token(user_id, username):
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "username": username, "iat": now,
               "exp": now + timedelta(minutes=settings.jwt_expiry_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)

def decode_access_token(token):
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm],
                             options={"require": ["sub", "iat", "exp"]})
        payload["sub"] = int(payload["sub"])
        return payload
    except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
        raise ValueError("Invalid or expired token. Please log in again.") from exc
