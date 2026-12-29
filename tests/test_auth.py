
import pytest
from datetime import datetime, timedelta, timezone

from media_review.security.passwords import (
    hash_password,
    verify_password
)
from media_review.security.tokens import (
    create_access_token,
    decode_access_token
)
from media_review.services.auth_service import AuthService
from media_review.config import settings


def test_password_hashing():
    encoded = hash_password("correct-password-123")

    assert encoded != "correct-password-123"
    assert verify_password("correct-password-123", encoded)


def test_wrong_password():
    encoded = hash_password("correct-password-123")

    assert not verify_password("wrong-password-123", encoded)


def test_password_salt_is_unique():
    first = hash_password("same-password-123")
    second = hash_password("same-password-123")

    assert first != second
    assert verify_password("same-password-123", first)
    assert verify_password("same-password-123", second)


def test_short_password_rejected():
    with pytest.raises(ValueError):
        hash_password("short")


def test_invalid_password_hash():
    assert not verify_password("password12345", "invalid-hash")


def test_register_user(app_env):
    result = AuthService().register(
        "alice",
        "alice@example.com",
        "alice-password-123"
    )

    assert result["username"] == "alice"
    assert result["user_id"] > 0


def test_duplicate_user_rejected(app_env):
    service = AuthService()

    service.register(
        "alice",
        "alice@example.com",
        "alice-password-123"
    )

    with pytest.raises(ValueError):
        service.register(
            "alice",
            "another@example.com",
            "another-password-123"
        )


def test_invalid_email_rejected(app_env):
    with pytest.raises(ValueError):
        AuthService().register(
            "alice",
            "invalid-email",
            "alice-password-123"
        )


def test_login_success(app_env):
    service = AuthService()

    service.register(
        "alice",
        "alice@example.com",
        "alice-password-123"
    )

    token = service.login(
        "alice",
        "alice-password-123"
    )

    payload = decode_access_token(token)

    assert payload["username"] == "alice"


def test_login_wrong_password(app_env):
    service = AuthService()

    service.register(
        "alice",
        "alice@example.com",
        "alice-password-123"
    )

    with pytest.raises(ValueError):
        service.login("alice", "wrong-password-123")


def test_jwt_roundtrip(app_env):
    token = create_access_token(10, "tester")

    payload = decode_access_token(token)

    assert payload["sub"] == 10
    assert payload["username"] == "tester"


def test_invalid_jwt_rejected(app_env):
    with pytest.raises(ValueError):
        decode_access_token("invalid.jwt.token")


def test_expired_jwt_rejected(app_env):
    import jwt

    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "10",
            "username": "tester",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1)
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm
    )

    with pytest.raises(ValueError):
        decode_access_token(token)
