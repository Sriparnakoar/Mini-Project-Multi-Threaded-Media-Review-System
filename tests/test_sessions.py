
import pytest

from media_review.security.tokens import create_access_token
from media_review import session


def test_save_and_load_session(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(
        session, "SESSION_DIR", tmp_path / ".sessions"
    )

    token = create_access_token(1, "alice")

    session.save_session(token, "alice")

    assert session.load_session("alice") == token


def test_multiple_profiles(app_env, tmp_path, monkeypatch):
    monkeypatch.setattr(
        session, "SESSION_DIR", tmp_path / ".sessions"
    )

    alice = create_access_token(1, "alice")
    bob = create_access_token(2, "bob")

    session.save_session(alice, "alice")
    session.save_session(bob, "bob")

    assert session.load_session("alice") == alice
    assert session.load_session("bob") == bob


def test_logout_clears_selected_profile(
    app_env, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        session, "SESSION_DIR", tmp_path / ".sessions"
    )

    token = create_access_token(1, "alice")

    session.save_session(token, "alice")
    session.clear_session("alice")

    assert session.load_session("alice") is None


def test_invalid_profile_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(
        session, "SESSION_DIR", tmp_path / ".sessions"
    )

    with pytest.raises(ValueError):
        session.get_session_file("../alice")
