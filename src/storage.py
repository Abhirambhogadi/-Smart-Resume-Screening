"""Safe Persistence for Uploaded Files, Screening Results, and Human Review Decisions."""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from src.config import OUTPUTS_DIR, SCREENING_HISTORY_PATH, UPLOADS_DIR


def ensure_runtime_dirs() -> None:
    """Create uploads and outputs directories if missing."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_filename(filename: str) -> str:
    """Strip path traversal characters and keep safe filename characters."""
    base = Path(filename).name
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return safe or "resume_upload.txt"


def save_uploaded_resume(filename: str, data: bytes) -> Path:
    """Persist an uploaded resume safely under uploads/ without path traversal."""
    ensure_runtime_dirs()
    safe_name = sanitize_filename(filename)
    target = UPLOADS_DIR / safe_name
    target.write_bytes(data)
    return target


def save_screening_snapshot(
    job_title: str,
    ranked_results: list[dict],
    classification_eval: dict | None = None,
    output_path: Path = SCREENING_HISTORY_PATH,
) -> Path:
    """Persist screening results and human review overrides safely as JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "job_title": job_title,
        "total_candidates": len(ranked_results),
        "results": ranked_results,
        "classification_evaluation": classification_eval or {},
    }
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def load_screening_snapshot(output_path: Path = SCREENING_HISTORY_PATH) -> dict | None:
    """Load saved screening snapshot if present and valid."""
    if not output_path.exists():
        return None
    try:
        return json.loads(output_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def export_rankings_csv(ranked_results: list[dict], mask_pii_fields: bool = True) -> str:
    """Export ranked candidate results to CSV string with optional PII protection."""
    buf = io.StringIO()
    fieldnames = [
        "rank",
        "resume_id",
        "candidate_name",
        "similarity_score_pct",
        "skill_match_pct",
        "combined_match_pct",
        "matched_skills",
        "missing_skills",
        "experience_years",
        "predicted_category",
        "cluster_label",
        "ai_advisory_label",
        "human_review_status",
        "reviewer_notes",
    ]
    if not mask_pii_fields:
        fieldnames.extend(["email", "phone"])

    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in ranked_results:
        filtered = {k: row.get(k, "") for k in fieldnames}
        if isinstance(filtered.get("matched_skills"), list):
            filtered["matched_skills"] = ", ".join(filtered["matched_skills"])
        if isinstance(filtered.get("missing_skills"), list):
            filtered["missing_skills"] = ", ".join(filtered["missing_skills"])
        writer.writerow(filtered)
    return buf.getvalue()
