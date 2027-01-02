import json
from datetime import datetime, timedelta, timezone

import pytest

from media_review import session
from media_review.repositories.session_repository import SessionRepository
from media_review.repositories.user_repository import UserRepository
from media_review.security.tokens import create_access_token


def _user(username="alice"):
    return UserRepository().create(
        username, f"{username}@example.com", "test-hash"
    )


def test_save_and_load_session(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSION_DIR", tmp_path / ".sessions")
    monkeypatch.setenv("MEDIA_REVIEW_TERMINAL_ID", "terminal-test")
    user_id = _user()
    token = create_access_token(user_id, "alice")

    session.save_session(token)
    loaded = session.load_session()

    assert loaded is not None
    assert loaded["token"] == token
    assert SessionRepository().get_active(loaded["session_id"])["user_id"] == user_id


def test_different_terminals_have_independent_sessions(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSION_DIR", tmp_path / ".sessions")
    alice_id = _user("alice")
    bob_id = _user("bob")

    monkeypatch.setenv("MEDIA_REVIEW_TERMINAL_ID", "terminal-one")
    alice_token = create_access_token(alice_id, "alice")
    session.save_session(alice_token)
    alice_session = session.load_session()

    monkeypatch.setenv("MEDIA_REVIEW_TERMINAL_ID", "terminal-two")
    bob_token = create_access_token(bob_id, "bob")
    session.save_session(bob_token)
    bob_session = session.load_session()

    assert alice_session["token"] == alice_token
    assert bob_session["token"] == bob_token
    assert alice_session["session_id"] != bob_session["session_id"]


def test_logout_revokes_current_terminal_session(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(session, "SESSION_DIR", tmp_path / ".sessions")
    monkeypatch.setenv("MEDIA_REVIEW_TERMINAL_ID", "terminal-logout")
    user_id = _user()
    session.save_session(create_access_token(user_id, "alice"))
    loaded = session.load_session()

    session.clear_session()

    assert session.load_session() is None
    assert SessionRepository().get_active(loaded["session_id"]) is None


def test_logout_all_revokes_all_sessions(app_env):
    user_id = _user()
    repo = SessionRepository()
    from datetime import datetime, timedelta, timezone
    repo.create("session-one", user_id,
                (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())
    repo.create("session-two", user_id,
                (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())

    assert repo.revoke_all(user_id) == 2
    assert repo.list_active(user_id) == []


def test_expired_session_is_deactivated(app_env):
    user_id = _user()
    repo = SessionRepository()
    repo.create("expired-session", user_id,
                (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat())

    assert repo.get_active("expired-session") is None
    assert repo.list_active(user_id) == []
