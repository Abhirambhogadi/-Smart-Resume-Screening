"""Thread-safe SQLite and PostgreSQL persistence for multi-user authentication, resumes, JDs, and screening results."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from src.config import DATA_DIR, IS_SERVERLESS

try:
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover - optional at import time before install
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]

DatabaseIntegrityError: tuple[type[Exception], ...] = (
    (sqlite3.IntegrityError, psycopg.IntegrityError)
    if psycopg is not None
    else (sqlite3.IntegrityError,)
)

_DEFAULT_DB_FILE = (
    Path(tempfile.gettempdir()) / "smart_resume_screening" / "app_state.db"
    if IS_SERVERLESS
    else DATA_DIR / "app_state.db"
)
DEFAULT_DB_PATH = Path(os.environ.get("SRSS_DB_PATH", str(_DEFAULT_DB_FILE)))


def resolve_database_url() -> str:
    """Return configured PostgreSQL connection URI if present in environment."""
    for env_key in (
        "SRSS_DATABASE_URL",
        "DATABASE_URL",
        "POSTGRES_URL",
        "POSTGRES_URL_NON_POOLING",
        "NEON_DATABASE_URL",
    ):
        val = os.environ.get(env_key, "").strip()
        if val.startswith(("postgres://", "postgresql://")):
            return val
    return ""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_postgres_dsn(target: Path | str) -> bool:
    return isinstance(target, str) and target.strip().startswith(("postgres://", "postgresql://"))


class Database:
    """Unified SQLite / PostgreSQL helper configured for concurrent multi-user web access."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        if db_path is not None:
            resolved_target: Path | str = db_path
        else:
            pg_url = resolve_database_url()
            resolved_target = pg_url if pg_url else DEFAULT_DB_PATH

        self.is_postgres = _is_postgres_dsn(resolved_target)
        if self.is_postgres:
            if psycopg is None:
                raise RuntimeError(
                    "PostgreSQL URL configured but psycopg is not installed. Install psycopg[binary]."
                )
            self.dsn = str(resolved_target).strip()
            self.db_path = Path(DEFAULT_DB_PATH)
            self.is_persistent = True
            self.backend_name = "postgresql"
        else:
            self.dsn = ""
            self.db_path = Path(resolved_target)
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            serverless_now = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
            self.is_persistent = not (
                serverless_now and str(self.db_path).startswith(str(Path(tempfile.gettempdir())))
            )
            self.backend_name = "sqlite"

        self.init_schema()

    def _sql(self, query: str) -> str:
        """Translate SQLite '?' placeholders to PostgreSQL '%s' when using Postgres."""
        if not self.is_postgres:
            return query
        return query.replace("?", "%s")

    @contextmanager
    def connect(self) -> Iterator[Any]:
        if self.is_postgres:
            assert psycopg is not None
            conn = psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=15)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
            return

        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=30000;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        id_pk = "SERIAL PRIMARY KEY" if self.is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
        statements = [
            f"""
            CREATE TABLE IF NOT EXISTS users (
                id {id_pk},
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'recruiter',
                created_at TEXT NOT NULL
            )
            """,
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON users (LOWER(email))",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_lower ON users (LOWER(username))",
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL,
                remember_me INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                token_hash TEXT PRIMARY KEY,
                expires_at TEXT NOT NULL,
                revoked_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            f"""
            CREATE TABLE IF NOT EXISTS user_resumes (
                id {id_pk},
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                resume_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                parsed_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(user_id, resume_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_jds (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                job_title TEXT NOT NULL,
                raw_text TEXT NOT NULL,
                custom_skills_json TEXT NOT NULL,
                min_experience_years REAL NOT NULL DEFAULT 0.0,
                parsed_jd_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS review_overrides (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                resume_id TEXT NOT NULL,
                status TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, resume_id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS screening_runs (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                bundle_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            f"""
            CREATE TABLE IF NOT EXISTS jobs (
                id {id_pk},
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                job_title TEXT NOT NULL,
                company_name TEXT NOT NULL DEFAULT '',
                raw_text TEXT NOT NULL,
                required_skills_json TEXT NOT NULL,
                preferred_skills_json TEXT NOT NULL DEFAULT '[]',
                min_education TEXT NOT NULL DEFAULT 'Any',
                min_experience_years REAL NOT NULL DEFAULT 0.0,
                required_certifications_json TEXT NOT NULL DEFAULT '[]',
                job_location TEXT NOT NULL DEFAULT '',
                employment_type TEXT NOT NULL DEFAULT 'Full-time',
                salary_range TEXT NOT NULL DEFAULT '',
                parsed_jd_json TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                prefs_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
        ]

        with self.connect() as conn:
            for stmt in statements:
                conn.execute(stmt)
            # Safe schema migration for existing sessions tables missing remember_me
            if self.is_postgres:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN IF NOT EXISTS remember_me INTEGER NOT NULL DEFAULT 1"
                )
            else:
                cols = [r["name"] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()]
                if "remember_me" not in cols:
                    conn.execute(
                        "ALTER TABLE sessions ADD COLUMN remember_me INTEGER NOT NULL DEFAULT 1"
                    )

    # ---- Deployment / Persistent Settings ----

    def get_setting(self, key: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT setting_value FROM app_settings WHERE setting_key = ?"),
                (key,),
            ).fetchone()
            return row["setting_value"] if row else None

    def set_setting_if_missing(self, key: str, value: str) -> str:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO app_settings (setting_key, setting_value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT (setting_key) DO NOTHING
                    """
                ),
                (key, value, now),
            )
            row = conn.execute(
                self._sql("SELECT setting_value FROM app_settings WHERE setting_key = ?"),
                (key,),
            ).fetchone()
            return row["setting_value"] if row else value

    # ---- User & Session operations ----

    def get_user_by_email(self, email: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT * FROM users WHERE LOWER(email) = LOWER(?)"),
                (email.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_username(self, username: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT * FROM users WHERE LOWER(username) = LOWER(?)"),
                (username.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT * FROM users WHERE id = ?"), (user_id,)
            ).fetchone()
            return dict(row) if row else None

    def create_user(
        self, username: str, email: str, full_name: str, password_hash: str, role: str = "recruiter"
    ) -> dict:
        now = _utc_now_iso()
        params = (
            username.strip(),
            email.strip().lower(),
            full_name.strip(),
            password_hash,
            role,
            now,
        )
        with self.connect() as conn:
            if self.is_postgres:
                row = conn.execute(
                    """
                    INSERT INTO users (username, email, full_name, password_hash, role, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    params,
                ).fetchone()
                return dict(row)
            cur = conn.execute(
                """
                INSERT INTO users (username, email, full_name, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                params,
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def create_session(
        self, token_hash: str, user_id: int, expires_at: str, remember_me: bool = True
    ) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO sessions (token_hash, user_id, expires_at, remember_me, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (token_hash) DO UPDATE SET
                        user_id = excluded.user_id,
                        expires_at = excluded.expires_at,
                        remember_me = excluded.remember_me
                    """
                ),
                (token_hash, user_id, expires_at, 1 if remember_me else 0, now),
            )

    def get_session_user(self, token_hash: str) -> dict | None:
        now = _utc_now_iso()
        with self.connect() as conn:
            row = conn.execute(
                self._sql(
                    """
                    SELECT u.id, u.username, u.email, u.full_name, u.role, s.expires_at, s.remember_me
                    FROM sessions s
                    JOIN users u ON u.id = s.user_id
                    WHERE s.token_hash = ? AND s.expires_at > ?
                    """
                ),
                (token_hash, now),
            ).fetchone()
            return dict(row) if row else None

    def delete_session(self, token_hash: str) -> None:
        with self.connect() as conn:
            conn.execute(
                self._sql("DELETE FROM sessions WHERE token_hash = ?"), (token_hash,)
            )

    def revoke_token(self, token_hash: str, expires_at: str = "") -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql("DELETE FROM sessions WHERE token_hash = ?"), (token_hash,)
            )
            conn.execute(
                self._sql(
                    """
                    INSERT INTO revoked_tokens (token_hash, expires_at, revoked_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT (token_hash) DO NOTHING
                    """
                ),
                (token_hash, expires_at or now, now),
            )

    def is_token_revoked(self, token_hash: str) -> bool:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT 1 AS ok FROM revoked_tokens WHERE token_hash = ?"),
                (token_hash,),
            ).fetchone()
            return row is not None

    # ---- Per-user Resume Workspace ----

    def upsert_resume(self, user_id: int, parsed_dict: dict) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO user_resumes (user_id, resume_id, filename, file_type, parsed_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, resume_id) DO UPDATE SET
                        filename = excluded.filename,
                        file_type = excluded.file_type,
                        parsed_json = excluded.parsed_json,
                        created_at = excluded.created_at
                    """
                ),
                (
                    user_id,
                    parsed_dict["resume_id"],
                    parsed_dict["filename"],
                    parsed_dict["file_type"],
                    json.dumps(parsed_dict),
                    now,
                ),
            )

    def list_resumes(self, user_id: int) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                self._sql("SELECT parsed_json FROM user_resumes WHERE user_id = ? ORDER BY id ASC"),
                (user_id,),
            ).fetchall()
            return [json.loads(r["parsed_json"]) for r in rows]

    def clear_resumes(self, user_id: int) -> None:
        with self.connect() as conn:
            conn.execute(self._sql("DELETE FROM user_resumes WHERE user_id = ?"), (user_id,))
            conn.execute(self._sql("DELETE FROM screening_runs WHERE user_id = ?"), (user_id,))

    # ---- Per-user Job Description ----

    def save_jd(
        self,
        user_id: int,
        job_title: str,
        raw_text: str,
        custom_skills: list[str],
        min_experience_years: float,
        parsed_jd: dict,
    ) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO user_jds (
                        user_id, job_title, raw_text, custom_skills_json,
                        min_experience_years, parsed_jd_json, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        job_title = excluded.job_title,
                        raw_text = excluded.raw_text,
                        custom_skills_json = excluded.custom_skills_json,
                        min_experience_years = excluded.min_experience_years,
                        parsed_jd_json = excluded.parsed_jd_json,
                        updated_at = excluded.updated_at
                    """
                ),
                (
                    user_id,
                    job_title,
                    raw_text,
                    json.dumps(custom_skills),
                    float(min_experience_years),
                    json.dumps(parsed_jd),
                    now,
                ),
            )

    def get_jd(self, user_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT * FROM user_jds WHERE user_id = ?"), (user_id,)
            ).fetchone()
            if not row:
                return None
            return {
                "job_title": row["job_title"],
                "raw_text": row["raw_text"],
                "custom_skills": json.loads(row["custom_skills_json"]),
                "min_experience_years": row["min_experience_years"],
                "parsed_jd": json.loads(row["parsed_jd_json"]),
                "updated_at": row["updated_at"],
            }

    # ---- Per-user Review Overrides & Screening Runs ----

    def set_review_override(self, user_id: int, resume_id: str, status: str, notes: str) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO review_overrides (user_id, resume_id, status, notes, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, resume_id) DO UPDATE SET
                        status = excluded.status,
                        notes = excluded.notes,
                        updated_at = excluded.updated_at
                    """
                ),
                (user_id, resume_id, status, notes, now),
            )

    def get_review_overrides(self, user_id: int) -> dict[str, dict]:
        with self.connect() as conn:
            rows = conn.execute(
                self._sql(
                    "SELECT resume_id, status, notes FROM review_overrides WHERE user_id = ?"
                ),
                (user_id,),
            ).fetchall()
            return {
                r["resume_id"]: {"status": r["status"], "notes": r["notes"]} for r in rows
            }

    def save_screening_bundle(self, user_id: int, bundle_dict: dict) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO screening_runs (user_id, bundle_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        bundle_json = excluded.bundle_json,
                        updated_at = excluded.updated_at
                    """
                ),
                (user_id, json.dumps(bundle_dict), now),
            )

    def get_screening_bundle(self, user_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT bundle_json FROM screening_runs WHERE user_id = ?"),
                (user_id,),
            ).fetchone()
            return json.loads(row["bundle_json"]) if row else None

    # ---- Per-user Multi-Job Requirements Management (Module 3) ----

    @staticmethod
    def _row_to_job_dict(row: Any) -> dict:
        return {
            "id": row["id"],
            "user_id": row["user_id"],
            "job_title": row["job_title"],
            "company_name": row["company_name"],
            "raw_text": row["raw_text"],
            "required_skills": json.loads(row["required_skills_json"]),
            "preferred_skills": json.loads(row["preferred_skills_json"]),
            "min_education": row["min_education"],
            "min_experience_years": row["min_experience_years"],
            "required_certifications": json.loads(row["required_certifications_json"]),
            "job_location": row["job_location"],
            "employment_type": row["employment_type"],
            "salary_range": row["salary_range"],
            "parsed_jd": json.loads(row["parsed_jd_json"]),
            "is_active": bool(row["is_active"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_jobs(self, user_id: int) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                self._sql("SELECT * FROM jobs WHERE user_id = ? ORDER BY is_active DESC, id ASC"),
                (user_id,),
            ).fetchall()
            return [self._row_to_job_dict(r) for r in rows]

    def get_job(self, user_id: int, job_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT * FROM jobs WHERE user_id = ? AND id = ?"),
                (user_id, job_id),
            ).fetchone()
            return self._row_to_job_dict(row) if row else None

    def get_active_job(self, user_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT * FROM jobs WHERE user_id = ? AND is_active = 1 ORDER BY id DESC LIMIT 1"),
                (user_id,),
            ).fetchone()
            if not row:
                row = conn.execute(
                    self._sql("SELECT * FROM jobs WHERE user_id = ? ORDER BY id ASC LIMIT 1"),
                    (user_id,),
                ).fetchone()
            return self._row_to_job_dict(row) if row else None

    def create_job(
        self,
        user_id: int,
        job_title: str,
        raw_text: str,
        required_skills: list[str],
        parsed_jd: dict,
        company_name: str = "",
        preferred_skills: list[str] | None = None,
        min_education: str = "Any",
        min_experience_years: float = 0.0,
        required_certifications: list[str] | None = None,
        job_location: str = "",
        employment_type: str = "Full-time",
        salary_range: str = "",
        set_active: bool = True,
    ) -> dict:
        now = _utc_now_iso()
        with self.connect() as conn:
            if set_active:
                conn.execute(self._sql("UPDATE jobs SET is_active = 0 WHERE user_id = ?"), (user_id,))
            params = (
                user_id,
                job_title,
                company_name,
                raw_text,
                json.dumps(required_skills),
                json.dumps(preferred_skills or []),
                min_education or "Any",
                float(min_experience_years),
                json.dumps(required_certifications or []),
                job_location,
                employment_type or "Full-time",
                salary_range,
                json.dumps(parsed_jd),
                1 if set_active else 0,
                now,
                now,
            )
            if self.is_postgres:
                row = conn.execute(
                    """
                    INSERT INTO jobs (
                        user_id, job_title, company_name, raw_text, required_skills_json,
                        preferred_skills_json, min_education, min_experience_years,
                        required_certifications_json, job_location, employment_type,
                        salary_range, parsed_jd_json, is_active, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    params,
                ).fetchone()
            else:
                cur = conn.execute(
                    """
                    INSERT INTO jobs (
                        user_id, job_title, company_name, raw_text, required_skills_json,
                        preferred_skills_json, min_education, min_experience_years,
                        required_certifications_json, job_location, employment_type,
                        salary_range, parsed_jd_json, is_active, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    params,
                )
                row = conn.execute("SELECT * FROM jobs WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._row_to_job_dict(row)

    def update_job(
        self,
        user_id: int,
        job_id: int,
        job_title: str,
        raw_text: str,
        required_skills: list[str],
        parsed_jd: dict,
        company_name: str = "",
        preferred_skills: list[str] | None = None,
        min_education: str = "Any",
        min_experience_years: float = 0.0,
        required_certifications: list[str] | None = None,
        job_location: str = "",
        employment_type: str = "Full-time",
        salary_range: str = "",
        set_active: bool | None = None,
    ) -> dict | None:
        now = _utc_now_iso()
        with self.connect() as conn:
            if set_active is True:
                conn.execute(self._sql("UPDATE jobs SET is_active = 0 WHERE user_id = ?"), (user_id,))
            conn.execute(
                self._sql(
                    """
                    UPDATE jobs SET
                        job_title = ?,
                        company_name = ?,
                        raw_text = ?,
                        required_skills_json = ?,
                        preferred_skills_json = ?,
                        min_education = ?,
                        min_experience_years = ?,
                        required_certifications_json = ?,
                        job_location = ?,
                        employment_type = ?,
                        salary_range = ?,
                        parsed_jd_json = ?,
                        updated_at = ?
                    WHERE user_id = ? AND id = ?
                    """
                ),
                (
                    job_title,
                    company_name,
                    raw_text,
                    json.dumps(required_skills),
                    json.dumps(preferred_skills or []),
                    min_education or "Any",
                    float(min_experience_years),
                    json.dumps(required_certifications or []),
                    job_location,
                    employment_type or "Full-time",
                    salary_range,
                    json.dumps(parsed_jd),
                    now,
                    user_id,
                    job_id,
                ),
            )
            if set_active is not None:
                conn.execute(
                    self._sql("UPDATE jobs SET is_active = ? WHERE user_id = ? AND id = ?"),
                    (1 if set_active else 0, user_id, job_id),
                )
            row = conn.execute(
                self._sql("SELECT * FROM jobs WHERE user_id = ? AND id = ?"),
                (user_id, job_id),
            ).fetchone()
            return self._row_to_job_dict(row) if row else None

    def set_active_job(self, user_id: int, job_id: int) -> dict | None:
        with self.connect() as conn:
            target = conn.execute(
                self._sql("SELECT id FROM jobs WHERE user_id = ? AND id = ?"),
                (user_id, job_id),
            ).fetchone()
            if not target:
                return None
            conn.execute(self._sql("UPDATE jobs SET is_active = 0 WHERE user_id = ?"), (user_id,))
            conn.execute(
                self._sql("UPDATE jobs SET is_active = 1 WHERE user_id = ? AND id = ?"),
                (user_id, job_id),
            )
            row = conn.execute(
                self._sql("SELECT * FROM jobs WHERE user_id = ? AND id = ?"),
                (user_id, job_id),
            ).fetchone()
            return self._row_to_job_dict(row) if row else None

    def delete_job(self, user_id: int, job_id: int) -> bool:
        with self.connect() as conn:
            cur = conn.execute(
                self._sql("DELETE FROM jobs WHERE user_id = ? AND id = ?"),
                (user_id, job_id),
            )
            deleted = cur.rowcount > 0
            if deleted:
                active = conn.execute(
                    self._sql("SELECT id FROM jobs WHERE user_id = ? AND is_active = 1"),
                    (user_id,),
                ).fetchone()
                if not active:
                    first = conn.execute(
                        self._sql("SELECT id FROM jobs WHERE user_id = ? ORDER BY id ASC LIMIT 1"),
                        (user_id,),
                    ).fetchone()
                    if first:
                        conn.execute(
                            self._sql("UPDATE jobs SET is_active = 1 WHERE id = ?"),
                            (first["id"],),
                        )
            return deleted

    # ---- Per-user Preferences / Settings ----

    def get_user_preferences(self, user_id: int) -> dict:
        defaults = {
            "mask_pii": True,
            "prefer_spacy": False,
            "default_clusters": 3,
            "cv_folds": 5,
        }
        with self.connect() as conn:
            row = conn.execute(
                self._sql("SELECT prefs_json FROM user_preferences WHERE user_id = ?"),
                (user_id,),
            ).fetchone()
            if not row:
                return defaults
            saved = json.loads(row["prefs_json"])
            return {**defaults, **saved}

    def save_user_preferences(self, user_id: int, prefs: dict) -> dict:
        merged = {**self.get_user_preferences(user_id), **prefs}
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                self._sql(
                    """
                    INSERT INTO user_preferences (user_id, prefs_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        prefs_json = excluded.prefs_json,
                        updated_at = excluded.updated_at
                    """
                ),
                (user_id, json.dumps(merged), now),
            )
        return merged
