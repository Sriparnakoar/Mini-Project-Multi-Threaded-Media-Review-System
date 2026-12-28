
import json
import os
from pathlib import Path
from datetime import datetime, timezone

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Session file location
SESSION_FILE = PROJECT_ROOT / "session.json"


def save_session(token):
    """
    Save the JWT token in a separate session.json file.
    """
    if not token or not isinstance(token, str):
        raise ValueError("A valid JWT token is required.")

    session_data = {
        "access_token": token,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    temp_file = SESSION_FILE.with_suffix(".tmp")

    try:
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(session_data, file, indent=4)

        # Replace the previous session atomically
        os.replace(temp_file, SESSION_FILE)

        # Restrict permissions where supported
        try:
            os.chmod(SESSION_FILE, 0o600)
        except OSError:
            pass

    finally:
        if temp_file.exists():
            temp_file.unlink()

    print("Login session saved successfully.")


def load_session():
    """
    Read the JWT token from session.json.
    """
    if not SESSION_FILE.exists():
        return None

    try:
        with open(SESSION_FILE, "r", encoding="utf-8") as file:
            session_data = json.load(file)

        token = session_data.get("access_token")

        if not isinstance(token, str) or not token:
            return None

        return token

    except (json.JSONDecodeError, OSError):
        return None


def clear_session():
    """
    Delete the session file during logout.
    """
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()
        print("Logged out successfully.")
    else:
        print("No active session found.")
