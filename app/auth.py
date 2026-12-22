"""Who may use the app. One list of users protects both the web page and the API.

Users come from the environment variable APP_USERS, never from the code:
    APP_USERS="asha:first-password,ravi:second-password"
Locally it lives in .env (not committed); when deployed, in the host's secrets.

To run without any login, set APP_OPEN=1. Open is a deliberate choice: with neither
APP_USERS nor APP_OPEN set, the app refuses to start.
"""
import os
import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials


def open_mode():
    """True if the owner chose to run the app without a login (APP_OPEN=1)."""
    return os.environ.get("APP_OPEN", "").strip().lower() in ("1", "true", "yes")


def load_users():
    """Return {username: password}. Fail closed: no users configured is an error,
    never a silent 'open to everyone', unless open mode was chosen explicitly."""
    if open_mode():
        return {}
    raw = os.environ.get("APP_USERS", "").strip()
    users = {}
    for item in raw.split(","):
        name, sep, password = item.strip().partition(":")     # passwords may contain ':'
        if sep and name and password:
            users[name] = password
    if not users:
        raise RuntimeError('No users configured. Set APP_USERS="name:password,name2:password2", '
                           "or APP_OPEN=1 to run without a login, in .env (local) or in the "
                           "host's secrets (deployed).")
    return users


def check_password(username, password):
    """True only for a known user with the right password (constant-time comparison)."""
    try:
        users = load_users()
    except RuntimeError:
        return False
    expected = users.get(username or "")
    if expected is None:
        secrets.compare_digest("x", "y")                       # same work for unknown users
        return False
    return secrets.compare_digest(expected.encode(), (password or "").encode())


_basic = HTTPBasic(auto_error=False)


def require_user(credentials: HTTPBasicCredentials = Depends(_basic)):
    """FastAPI dependency for API routes: HTTP Basic login with the same users."""
    if open_mode():
        return "anonymous"
    if credentials is None or not check_password(credentials.username, credentials.password):
        raise HTTPException(status_code=401, detail="Login required",
                            headers={"WWW-Authenticate": "Basic"})
    return credentials.username
