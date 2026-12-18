"""Secure authentication, PBKDF2 password hashing, and stateless HS256 JWT session management."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Cookie, Depends, Header, HTTPException, Request, status

from backend.db import DEFAULT_DB_PATH, Database

_DB_INIT_LOCK = threading.Lock()
_SECRET_LOCK = threading.Lock()

SESSION_COOKIE_NAME = "srss_session"
SESSION_TTL_HOURS = int(os.environ.get("SRSS_SESSION_TTL_HOURS", "24"))
DEMO_EMAIL = os.environ.get("SRSS_DEMO_EMAIL", "recruiter@smartscreen.ai")
DEMO_PASSWORD = os.environ.get("SRSS_DEMO_PASSWORD", "Recruiter@2026")


def _is_serverless() -> bool:
    return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def get_jwt_secret(db: Database | None = None) -> bytes:
    """Resolve the HMAC-SHA256 signing key consistently across workers and instances."""
    for env_key in ("SRSS_JWT_SECRET", "JWT_SECRET_KEY", "SRSS_SECRET_KEY"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return hashlib.sha256(val.encode("utf-8")).digest()

    if _is_serverless():
        # All scaled serverless instances of a Vercel deployment share deployment/project metadata.
        fingerprint = "|".join(
            os.environ.get(k, "")
            for k in (
                "VERCEL_PROJECT_ID",
                "VERCEL_DEPLOYMENT_ID",
                "VERCEL_GIT_REPO_ID",
                "VERCEL_PROJECT_PRODUCTION_URL",
                "VERCEL_URL",
                "VERCEL_ENV",
                "AWS_LAMBDA_FUNCTION_NAME",
            )
        ) + f"|{DEMO_EMAIL}"
        return hashlib.sha256(fingerprint.encode("utf-8")).digest()

    base_dir = db.db_path.parent if db is not None else Path(DEFAULT_DB_PATH).parent
    secret_path = base_dir / ".jwt_secret"
    with _SECRET_LOCK:
        if secret_path.exists():
            stored = secret_path.read_text(encoding="utf-8").strip()
            if stored:
                return hashlib.sha256(stored.encode("utf-8")).digest()
        secret_path.parent.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_urlsafe(48)
        secret_path.write_text(generated, encoding="utf-8")
        return hashlib.sha256(generated.encode("utf-8")).digest()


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


def create_access_token(
    user: dict,
    db: Database | None = None,
    ttl_hours: int | None = None,
) -> tuple[str, str]:
    """Create a stateless HS256 JWT containing user identity claims and expiration."""
    now = datetime.now(timezone.utc)
    exp_dt = now + timedelta(hours=SESSION_TTL_HOURS if ttl_hours is None else ttl_hours)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user["id"]),
        "username": user["username"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user.get("role", "recruiter"),
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int(exp_dt.timestamp()),
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(get_jwt_secret(db), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"
    return token, exp_dt.isoformat()


def decode_access_token(token: str, db: Database | None = None) -> dict | None:
    """Verify an HS256 JWT signature and expiration, returning claims or None."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        if header.get("alg") != "HS256" or header.get("typ") != "JWT":
            return None
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = _b64url_encode(
            hmac.new(get_jwt_secret(db), signing_input, hashlib.sha256).digest()
        )
        if not hmac.compare_digest(expected_sig, sig_b64):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)):
            return None
        if int(exp) <= int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


def create_user_session(db: Database, user_id: int, user: dict | None = None) -> tuple[str, str]:
    """Generate a signed HS256 JWT session token and record its hash for local audit/revocation."""
    user_record = user or db.get_user_by_id(user_id)
    if not user_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User record not found while creating session.",
        )
    raw_token, expires_at = create_access_token(user_record, db=db)
    db.create_session(hash_session_token(raw_token), user_id, expires_at)
    return raw_token, expires_at


def ensure_demo_recruiter(db: Database) -> dict:
    """Ensure the demo recruiter account exists so reviewers can sign in smoothly."""
    existing = db.get_user_by_email(DEMO_EMAIL)
    if existing:
        return existing
    try:
        return db.create_user(
            username="demo_recruiter",
            email=DEMO_EMAIL,
            full_name="Demo Recruiter",
            password_hash=hash_password(DEMO_PASSWORD),
            role="recruiter",
        )
    except sqlite3.IntegrityError:
        found = db.get_user_by_email(DEMO_EMAIL)
        if found:
            return found
        raise


def _resolve_user_from_jwt_claims(db: Database, claims: dict) -> dict | None:
    """Resolve user record from verified JWT claims, safely syncing ephemeral serverless DBs."""
    email = str(claims.get("email") or "").strip().lower()
    username = str(claims.get("username") or "").strip()
    full_name = str(claims.get("full_name") or username or "Recruiter").strip()
    role = str(claims.get("role") or "recruiter").strip()

    if email == DEMO_EMAIL.strip().lower():
        if not _demo_login_enabled():
            return None
        user = ensure_demo_recruiter(db)
    else:
        user = db.get_user_by_email(email) if email else None
        if not user and claims.get("sub"):
            try:
                by_id = db.get_user_by_id(int(claims["sub"]))
                if by_id and (not email or by_id["email"].lower() == email):
                    user = by_id
            except (TypeError, ValueError):
                pass
        if not user and _is_serverless() and email and username:
            # Stateless JWT verified across serverless instances whose /tmp SQLite is cold.
            target_username = username
            if db.get_user_by_username(target_username):
                target_username = f"{username}_{secrets.token_hex(3)}"
            try:
                user = db.create_user(
                    username=target_username,
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(secrets.token_urlsafe(32)),
                    role=role,
                )
            except sqlite3.IntegrityError:
                user = db.get_user_by_email(email)

    if not user:
        return None
    exp_iso = datetime.fromtimestamp(int(claims["exp"]), tz=timezone.utc).isoformat()
    return {
        "id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "expires_at": exp_iso,
    }


def extract_bearer_or_cookie_token(
    authorization: str | None = Header(default=None),
    srss_session: str | None = Cookie(default=None),
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        candidate = authorization.split(" ", 1)[1].strip()
        if candidate and candidate.lower() not in {"null", "undefined"}:
            return candidate
    if srss_session:
        candidate = srss_session.strip()
        if candidate and candidate.lower() not in {"null", "undefined"}:
            return candidate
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
            if _demo_login_enabled():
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
    token_hash = hash_session_token(token)
    if db.is_token_revoked(token_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )

    if "." in token:
        claims = decode_access_token(token, db=db)
        user = _resolve_user_from_jwt_claims(db, claims) if claims else None
    else:
        user = db.get_session_user(token_hash)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )
    return user

def _demo_login_enabled() -> bool:
    setting = os.environ.get("SRSS_ENABLE_DEMO_LOGIN")

    if setting is not None:
        return setting.strip().lower() in {"1", "true", "yes", "on"}

    return not _is_serverless()
