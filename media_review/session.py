

import json
import os
import re
import uuid
from pathlib import Path
from datetime import datetime, timezone

from media_review.security.tokens import decode_access_token

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SESSION_DIR = PROJECT_ROOT / ".sessions"


def get_session_file(profile):
    """Return a safe session-file path for a user profile."""
    if not profile or not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", profile):
        raise ValueError("Invalid profile name.")

    return SESSION_DIR / f"{profile.lower()}.json"


def save_session(token, profile):
    if not token or not isinstance(token, str):
        raise ValueError("A valid JWT token is required.")

    # Check that the token is valid before saving it.
    payload = decode_access_token(token)

    session_file = get_session_file(profile)
    session_file.parent.mkdir(parents=True, exist_ok=True)

    session_data = {
        "access_token": token,
        "username": payload["username"],
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    # Use a unique temporary file before atomic replacement.
    temp_file = session_file.with_name(
        f"{session_file.stem}.{uuid.uuid4().hex}.tmp"
    )

    try:
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(session_data, file, indent=4)

        os.replace(temp_file, session_file)

        try:
            os.chmod(session_file, 0o600)
        except OSError:
            pass

    finally:
        if temp_file.exists():
            temp_file.unlink()

    print(f"Session created for profile.")


def load_session(profile):
    session_file = get_session_file(profile)

    if not session_file.exists():
        return None

    try:
        with open(session_file, "r", encoding="utf-8") as file:
            session_data = json.load(file)

        token = session_data.get("access_token")

        if not isinstance(token, str) or not token:
            raise ValueError("Invalid session token.")

        # Validate signature and expiry on every session load.
        decode_access_token(token)

        return token

    except (ValueError, json.JSONDecodeError, OSError):
        # Remove invalid or expired session.
        session_file.unlink(missing_ok=True)
        print("Session expired or invalid. Please log in again.")
        return None


def clear_session(profile):
    session_file = get_session_file(profile)

    if session_file.exists():
        session_file.unlink()
        print(f"Logged out from profile '{profile}'.")
    else:
        print("No active session found.")
