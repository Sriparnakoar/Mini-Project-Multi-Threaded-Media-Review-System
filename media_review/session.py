import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from media_review.config import settings
from media_review.repositories.session_repository import SessionRepository
from media_review.security.tokens import decode_access_token

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SESSION_DIR = PROJECT_ROOT / ".sessions"


def _windows_powershell_pid():
    """Find the PowerShell ancestor, even when a Python launcher is in between.

    On Windows, `python` may be a launcher/shim. Using only os.getppid() can
    therefore identify that short-lived launcher instead of the persistent
    PowerShell window. Toolhelp lets us walk the process-parent chain without
    adding a third-party dependency.
    """
    if os.name != "nt":
        return None

    import ctypes
    from ctypes import wintypes

    TH32CS_SNAPPROCESS = 0x00000002
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == INVALID_HANDLE_VALUE:
        return None

    processes = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            while True:
                processes[int(entry.th32ProcessID)] = (
                    int(entry.th32ParentProcessID), entry.szExeFile.lower()
                )
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snapshot)

    pid = os.getpid()
    for _ in range(12):
        info = processes.get(pid)
        if not info:
            break
        parent_pid, executable = info
        if executable in {"powershell.exe", "pwsh.exe"}:
            # Return the persistent PowerShell process ID, not the short-lived
            # Python process ID. Each `python media_review.py ...` invocation
            # starts a new Python process, so using `pid` creates a different
            # session filename for every command.
            return pid
        pid = parent_pid
    return None

def _terminal_id():
    windows_terminal_id = os.getenv("WT_SESSION")
    powershell_pid = _windows_powershell_pid()

    # Windows Terminal split panes share WT_SESSION.
    # PowerShell PID distinguishes individual panes.
    if windows_terminal_id and powershell_pid is not None:
        return f"wt_{windows_terminal_id}_terminal_{powershell_pid}"

    if powershell_pid is not None:
        return f"terminal_{powershell_pid}"

    if windows_terminal_id:
        return f"wt_{windows_terminal_id}"

    return f"terminal_{os.getppid()}"
# def get_session_file():
#     return SESSION_DIR / f"{_terminal_id()}.json"
def get_session_file(profile=None):
    suffix = f"_{profile}" if profile and profile != "default" else ""
    return SESSION_DIR / f"{_terminal_id()}{suffix}.json"

def save_session(token, profile=None):
    payload = decode_access_token(token)
    session_id = uuid.uuid4().hex + uuid.uuid4().hex
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_expiry_minutes
    )
    SessionRepository().create(
        session_id, payload["sub"], expires_at.isoformat()
    )

    session_file = get_session_file(profile)
    session_file.parent.mkdir(parents=True, exist_ok=True)
    temp_file = session_file.with_name(
        f"{session_file.stem}.{uuid.uuid4().hex}.tmp"
    )
    try:
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump({
                "session_id": session_id,
                "access_token": token,
                "username": payload["username"],
                "created_at": datetime.now(timezone.utc).isoformat()
            }, file, indent=2)
        os.replace(temp_file, session_file)
        try:
            os.chmod(session_file, 0o600)
        except OSError:
            pass
    finally:
        if temp_file.exists():
            temp_file.unlink()

def load_session(profile=None):
    session_file = get_session_file(profile)

    if not session_file.exists():
        return None

    try:
        with open(session_file, "r", encoding="utf-8") as file:
            data = json.load(file)

        token = data.get("access_token")
        session_id = data.get("session_id")

        if not isinstance(token, str) or not isinstance(session_id, str):
            raise ValueError("Invalid local session file.")

        payload = decode_access_token(token)

        db_session = SessionRepository().get_active(session_id)

        if not db_session or db_session["user_id"] != payload["sub"]:
            raise ValueError("Session is inactive or expired.")

        return {
            "token": token,
            "session_id": session_id
        }

    except (ValueError, TypeError, json.JSONDecodeError, OSError):
        session_file.unlink(missing_ok=True)
        print("Session expired or invalid. Please log in again.")
        return None
# def load_session():
#     session_file = get_session_file()
#     if not session_file.exists():
#         return None
#     try:
#         with open(session_file, "r", encoding="utf-8") as file:
#             data = json.load(file)
#         token = data.get("access_token")
#         session_id = data.get("session_id")
#         if not isinstance(token, str) or not isinstance(session_id, str):
#             raise ValueError("Invalid local session file.")
#         payload = decode_access_token(token)
#         db_session = SessionRepository().get_active(session_id)
#         if not db_session or db_session["user_id"] != payload["sub"]:
#             raise ValueError("Session is inactive or expired.")
#         return {"token": token, "session_id": session_id}
#     except (ValueError, TypeError, json.JSONDecodeError, OSError):
#         session_file.unlink(missing_ok=True)
#         print("Session expired or invalid. Please log in again.")
#         return None


def clear_session(profile=None):
    session_file = get_session_file(profile)
    if not session_file.exists():
        print("No active session found in this terminal.")
        return
    try:
        with open(session_file, "r", encoding="utf-8") as file:
            data = json.load(file)
        session_id = data.get("session_id")
        if session_id:
            SessionRepository().revoke(session_id)
    except (OSError, json.JSONDecodeError):
        pass
    session_file.unlink(missing_ok=True)
    print("Logged out from this terminal.")


def clear_local_session(profile=None):
    get_session_file(profile).unlink(missing_ok=True)
