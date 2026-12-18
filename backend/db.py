"""Thread-safe SQLite persistence for multi-user authentication, resumes, JDs, and screening results."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from src.config import DATA_DIR, IS_SERVERLESS

_DEFAULT_DB_FILE = (
    Path(tempfile.gettempdir()) / "smart_resume_screening" / "app_state.db"
    if IS_SERVERLESS
    else DATA_DIR / "app_state.db"
)
DEFAULT_DB_PATH = Path(os.environ.get("SRSS_DB_PATH", str(_DEFAULT_DB_FILE)))


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """SQLite database helper configured for concurrent multi-user web access."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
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
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'recruiter',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS user_resumes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    resume_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    parsed_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(user_id, resume_id),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS user_jds (
                    user_id INTEGER PRIMARY KEY,
                    job_title TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    custom_skills_json TEXT NOT NULL,
                    min_experience_years REAL NOT NULL DEFAULT 0.0,
                    parsed_jd_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS review_overrides (
                    user_id INTEGER NOT NULL,
                    resume_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, resume_id),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS screening_runs (
                    user_id INTEGER PRIMARY KEY,
                    bundle_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    token_hash TEXT PRIMARY KEY,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT NOT NULL
                );
                """
            )

    # ---- User & Session operations ----

    def get_user_by_email(self, email: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),)
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_username(self, username: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username.strip(),)
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row) if row else None

    def create_user(
        self, username: str, email: str, full_name: str, password_hash: str, role: str = "recruiter"
    ) -> dict:
        now = _utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (username, email, full_name, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (username.strip(), email.strip().lower(), full_name.strip(), password_hash, role, now),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def create_session(self, token_hash: str, user_id: int, expires_at: str) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token_hash, user_id, expires_at, now),
            )

    def get_session_user(self, token_hash: str) -> dict | None:
        now = _utc_now_iso()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT u.id, u.username, u.email, u.full_name, u.role, s.expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at > ?
                """,
                (token_hash, now),
            ).fetchone()
            return dict(row) if row else None

    def delete_session(self, token_hash: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))

    def revoke_token(self, token_hash: str, expires_at: str = "") -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            conn.execute(
                """
                INSERT OR IGNORE INTO revoked_tokens (token_hash, expires_at, revoked_at)
                VALUES (?, ?, ?)
                """,
                (token_hash, expires_at or now, now),
            )

    def is_token_revoked(self, token_hash: str) -> bool:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM revoked_tokens WHERE token_hash = ?", (token_hash,)
            ).fetchone()
            return row is not None

    # ---- Per-user Resume Workspace ----

    def upsert_resume(self, user_id: int, parsed_dict: dict) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO user_resumes (user_id, resume_id, filename, file_type, parsed_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, resume_id) DO UPDATE SET
                    filename = excluded.filename,
                    file_type = excluded.file_type,
                    parsed_json = excluded.parsed_json,
                    created_at = excluded.created_at
                """,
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
                "SELECT parsed_json FROM user_resumes WHERE user_id = ? ORDER BY id ASC",
                (user_id,),
            ).fetchall()
            return [json.loads(r["parsed_json"]) for r in rows]

    def clear_resumes(self, user_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM user_resumes WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM screening_runs WHERE user_id = ?", (user_id,))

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
                """,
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
                "SELECT * FROM user_jds WHERE user_id = ?", (user_id,)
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
                """
                INSERT INTO review_overrides (user_id, resume_id, status, notes, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, resume_id) DO UPDATE SET
                    status = excluded.status,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (user_id, resume_id, status, notes, now),
            )

    def get_review_overrides(self, user_id: int) -> dict[str, dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT resume_id, status, notes FROM review_overrides WHERE user_id = ?",
                (user_id,),
            ).fetchall()
            return {
                r["resume_id"]: {"status": r["status"], "notes": r["notes"]} for r in rows
            }

    def save_screening_bundle(self, user_id: int, bundle_dict: dict) -> None:
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO screening_runs (user_id, bundle_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    bundle_json = excluded.bundle_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, json.dumps(bundle_dict), now),
            )

    def get_screening_bundle(self, user_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT bundle_json FROM screening_runs WHERE user_id = ?", (user_id,)
            ).fetchone()
            return json.loads(row["bundle_json"]) if row else None
