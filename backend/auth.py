"""Secure authentication, PBKDF2 password hashing, and persistent HS256 JWT session management."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Cookie, Depends, Header, HTTPException, Request, status

from backend.db import DEFAULT_DB_PATH, Database, DatabaseIntegrityError

logger = logging.getLogger(__name__)

_DB_INIT_LOCK = threading.Lock()
_SECRET_LOCK = threading.Lock()
_WARNED_EPHEMERAL_SECRET = False

SESSION_COOKIE_NAME = "srss_session"
SESSION_TTL_HOURS = int(os.environ.get("SRSS_SESSION_TTL_HOURS", "24"))
REMEMBER_ME_DAYS = int(os.environ.get("SRSS_REMEMBER_ME_DAYS", "30"))
REMEMBER_ME_HOURS = max(SESSION_TTL_HOURS, REMEMBER_ME_DAYS * 24)
DEMO_EMAIL = os.environ.get("SRSS_DEMO_EMAIL", "recruiter@smartscreen.ai")
DEMO_PASSWORD = os.environ.get("SRSS_DEMO_PASSWORD", "Recruiter@2026")


def _is_serverless() -> bool:
    return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def _ttl_hours_for_session(remember_me: bool) -> int:
    return REMEMBER_ME_HOURS if remember_me else SESSION_TTL_HOURS


def get_jwt_secret(db: Database | None = None) -> bytes:
    """Resolve the HMAC-SHA256 signing key consistently across restarts and scaled instances."""
    global _WARNED_EPHEMERAL_SECRET

    for env_key in ("SRSS_JWT_SECRET", "JWT_SECRET_KEY", "SRSS_SECRET_KEY"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return hashlib.sha256(val.encode("utf-8")).digest()

    if db is not None and db.is_postgres:
        with _SECRET_LOCK:
            existing = db.get_setting("jwt_secret")
            if existing:
                return hashlib.sha256(existing.encode("utf-8")).digest()
            generated = secrets.token_urlsafe(48)
            persisted = db.set_setting_if_missing("jwt_secret", generated)
            return hashlib.sha256(persisted.encode("utf-8")).digest()

    if _is_serverless():
        if not _WARNED_EPHEMERAL_SECRET:
            logger.warning(
                "SRSS_JWT_SECRET is not set in serverless environment; using project-derived fallback key. "
                "Set SRSS_JWT_SECRET and DATABASE_URL for production persistence."
            )
            _WARNED_EPHEMERAL_SECRET = True
        # Only use deployment-stable variables (exclude per-deploy VERCEL_DEPLOYMENT_ID / VERCEL_URL)
        # so valid sessions survive redeployments and scaled instance hops.
        fingerprint = "|".join(
            os.environ.get(k, "")
            for k in (
                "VERCEL_PROJECT_ID",
                "VERCEL_GIT_REPO_ID",
                "VERCEL_PROJECT_PRODUCTION_URL",
                "VERCEL_ENV",
            )
        ) + f"|{DEMO_EMAIL}"
        return hashlib.sha256(fingerprint.encode("utf-8")).digest()

    base_dir = db.db_path.parent if db is not None else Path(DEFAULT_DB_PATH).parent
    secret_path = base_dir / ".jwt_secret"
    with _SECRET_LOCK:
        if db is not None and db.is_persistent:
            db_secret = db.get_setting("jwt_secret")
            if db_secret:
                return hashlib.sha256(db_secret.encode("utf-8")).digest()

        if secret_path.exists():
            stored = secret_path.read_text(encoding="utf-8").strip()
            if stored:
                if db is not None and db.is_persistent:
                    db.set_setting_if_missing("jwt_secret", stored)
                return hashlib.sha256(stored.encode("utf-8")).digest()

        secret_path.parent.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_urlsafe(48)
        if db is not None and db.is_persistent:
            generated = db.set_setting_if_missing("jwt_secret", generated)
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
    """Hash session token before storing in DB so raw tokens never sit at rest."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    user: dict,
    db: Database | None = None,
    ttl_hours: int | None = None,
    remember_me: bool = True,
) -> tuple[str, str]:
    """Create a stateless HS256 JWT containing user identity claims, remember_me flag, and expiration."""
    now = datetime.now(timezone.utc)
    hours = _ttl_hours_for_session(remember_me) if ttl_hours is None else ttl_hours
    exp_dt = now + timedelta(hours=hours)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user["id"]),
        "username": user["username"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user.get("role", "recruiter"),
        "rem": bool(remember_me),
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


def create_user_session(
    db: Database,
    user_id: int,
    user: dict | None = None,
    remember_me: bool = True,
) -> tuple[str, str]:
    """Generate a signed HS256 JWT session token and record its hash for audit/revocation."""
    user_record = user or db.get_user_by_id(user_id)
    if not user_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User record not found while creating session.",
        )
    raw_token, expires_at = create_access_token(
        user_record, db=db, remember_me=remember_me
    )
    db.create_session(
        hash_session_token(raw_token),
        user_id,
        expires_at,
        remember_me=remember_me,
    )
    return raw_token, expires_at


def ensure_demo_recruiter(db: Database) -> dict:
    """Ensure the demo recruiter account exists when demo login is enabled."""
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
    except DatabaseIntegrityError:
        found = db.get_user_by_email(DEMO_EMAIL)
        if found:
            return found
        raise


def _resolve_user_from_jwt_claims(db: Database, claims: dict) -> dict | None:
    """Resolve user record from verified JWT claims.

    When using persistent storage (PostgreSQL or local disk SQLite), accounts are
    never synthesized dynamically from JWTs — the account must exist in DB.
    Only ephemeral serverless SQLite (without DATABASE_URL) keeps the cold-start bridge.
    """
    email = str(claims.get("email") or "").strip().lower()
    username = str(claims.get("username") or "").strip()
    full_name = str(claims.get("full_name") or username or "Recruiter").strip()
    role = str(claims.get("role") or "recruiter").strip()

    if email == DEMO_EMAIL.strip().lower():
        if not _demo_login_enabled():
            return None
        user = ensure_demo_recruiter(db)
    else:
        user = None
        if claims.get("sub"):
            try:
                by_id = db.get_user_by_id(int(claims["sub"]))
                if by_id and (not email or by_id["email"].lower() == email):
                    user = by_id
            except (TypeError, ValueError):
                pass
        if not user and email:
            user = db.get_user_by_email(email)

        if not user and not db.is_persistent and _is_serverless() and email and username:
            # Cold ephemeral /tmp container fallback only when no persistent DB is configured.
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
            except DatabaseIntegrityError:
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
        "remember_me": bool(claims.get("rem", True)),
    }


def _clean_candidate_token(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() in {"null", "undefined"}:
        return None
    return cleaned


def extract_candidate_tokens(
    authorization: str | None = Header(default=None),
    srss_session: str | None = Cookie(default=None),
) -> list[tuple[str, str]]:
    """Return ordered unique (source, token) candidates from Bearer header and HttpOnly cookie."""
    candidates: list[tuple[str, str]] = []
    seen: set[str] = set()
    if authorization and authorization.lower().startswith("bearer "):
        tok = _clean_candidate_token(authorization.split(" ", 1)[1])
        if tok and tok not in seen:
            candidates.append(("bearer", tok))
            seen.add(tok)
    cookie_tok = _clean_candidate_token(srss_session)
    if cookie_tok and cookie_tok not in seen:
        candidates.append(("cookie", cookie_tok))
    return candidates


def extract_bearer_or_cookie_token(
    authorization: str | None = Header(default=None),
    srss_session: str | None = Cookie(default=None),
) -> str | None:
    candidates = extract_candidate_tokens(authorization=authorization, srss_session=srss_session)
    return candidates[0][1] if candidates else None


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


def _validate_single_token(db: Database, token: str) -> tuple[dict, dict | None] | None:
    token_hash = hash_session_token(token)
    if db.is_token_revoked(token_hash):
        return None
    if "." in token:
        claims = decode_access_token(token, db=db)
        user = _resolve_user_from_jwt_claims(db, claims) if claims else None
        return (user, claims) if user else None
    user = db.get_session_user(token_hash)
    if user:
        user["remember_me"] = bool(user.get("remember_me", 1))
        return (user, None)
    return None


def get_current_user(
    request: Request,
    candidates: list[tuple[str, str]] = Depends(extract_candidate_tokens),
) -> dict:
    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    db: Database = resolve_db(request.app)
    for source, token in candidates:
        resolved = _validate_single_token(db, token)
        if resolved:
            user, claims = resolved
            request.state.auth_source = source
            request.state.auth_token = token
            request.state.auth_claims = claims
            return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Session expired or invalid. Please sign in again.",
    )


def maybe_refresh_session(
    request: Request,
    db: Database,
    user: dict,
) -> tuple[str, str, bool] | None:
    """Perform sliding renewal when half the TTL elapsed or session was restored via cookie alone."""
    claims = getattr(request.state, "auth_claims", None)
    auth_source = getattr(request.state, "auth_source", "bearer")
    current_token = getattr(request.state, "auth_token", None)
    remember_me = bool(user.get("remember_me", True))

    should_refresh = auth_source == "cookie"
    if claims and isinstance(claims.get("exp"), (int, float)) and isinstance(claims.get("iat"), (int, float)):
        now_ts = int(datetime.now(timezone.utc).timestamp())
        total_span = max(1, int(claims["exp"]) - int(claims["iat"]))
        remaining = int(claims["exp"]) - now_ts
        if remaining <= total_span // 2:
            should_refresh = True

    if not should_refresh:
        return None

    new_token, new_expires_at = create_user_session(
        db,
        user["id"],
        user=user,
        remember_me=remember_me,
    )
    user["expires_at"] = new_expires_at
    if current_token:
        # Leave the previous token usable only until its grace window or clean its session row
        db.delete_session(hash_session_token(current_token))
    return new_token, new_expires_at, remember_me


def _demo_login_enabled() -> bool:
    setting = os.environ.get("SRSS_ENABLE_DEMO_LOGIN")
    if setting is not None:
        return setting.strip().lower() in {"1", "true", "yes", "on"}
    return not _is_serverless()
