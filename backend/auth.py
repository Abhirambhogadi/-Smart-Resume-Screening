"""Secure authentication, PBKDF2 password hashing, and session token management."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
from datetime import datetime, timedelta, timezone

from fastapi import Cookie, Depends, Header, HTTPException, Request, status

from backend.db import Database

_DB_INIT_LOCK = threading.Lock()

SESSION_COOKIE_NAME = "srss_session"
SESSION_TTL_HOURS = int(os.environ.get("SRSS_SESSION_TTL_HOURS", "24"))
DEMO_EMAIL = os.environ.get("SRSS_DEMO_EMAIL", "recruiter@smartscreen.ai")
DEMO_PASSWORD = os.environ.get("SRSS_DEMO_PASSWORD", "Recruiter@2026")


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and a 16-byte random salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256$120000${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password in constant time against stored PBKDF2 hash."""
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def hash_session_token(raw_token: str) -> str:
    """Hash session token before storing in SQLite so raw tokens never sit at rest."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_user_session(db: Database, user_id: int) -> tuple[str, str]:
    """Generate a cryptographically secure session token and store its hash."""
    raw_token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=SESSION_TTL_HOURS)).isoformat()
    db.create_session(hash_session_token(raw_token), user_id, expires_at)
    return raw_token, expires_at


def ensure_demo_recruiter(db: Database) -> dict:
    """Ensure the demo recruiter account exists so reviewers can sign in smoothly."""
    existing = db.get_user_by_email(DEMO_EMAIL)
    if existing:
        return existing
    return db.create_user(
        username="demo_recruiter",
        email=DEMO_EMAIL,
        full_name="Demo Recruiter",
        password_hash=hash_password(DEMO_PASSWORD),
        role="recruiter",
    )


def extract_bearer_or_cookie_token(
    authorization: str | None = Header(default=None),
    srss_session: str | None = Cookie(default=None),
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    if srss_session:
        return srss_session.strip()
    return None


def resolve_db(app) -> Database:
    """Return initialized Database from app.state, lazily initializing if lifespan was skipped."""
    db = getattr(app.state, "db", None)
    if db is not None:
        return db
    with _DB_INIT_LOCK:
        db = getattr(app.state, "db", None)
        if db is None:
            db_path = getattr(app.state, "db_path", None)
            db = Database(db_path) if db_path else Database()
            ensure_demo_recruiter(db)
            app.state.db = db
        return db


def get_db(request: Request) -> Database:
    return resolve_db(request.app)


def get_current_user(
    request: Request,
    token: str | None = Depends(extract_bearer_or_cookie_token),
) -> dict:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    db: Database = resolve_db(request.app)
    user = db.get_session_user(hash_session_token(token))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )
    return user
