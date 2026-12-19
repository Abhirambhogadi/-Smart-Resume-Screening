"""Module 1: Resume Upload, Multi-Format Text Extraction, and Information Parsing."""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import BinaryIO

from docx import Document
import pdfplumber
from PyPDF2 import PdfReader

from src.config import (
    ALL_KNOWN_SKILLS,
    EDUCATION_KEYWORDS,
    MAX_FILE_SIZE_MB,
    SKILL_ALIASES,
    SUPPORTED_RESUME_EXTENSIONS,
)


@dataclass
class ParsedResume:
    """Structured representation of a parsed candidate resume (Report Data Description)."""

    resume_id: str
    filename: str
    file_type: str
    candidate_name: str
    email: str
    phone: str
    education: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    experience_years: float = 0.0
    experience_summary: list[str] = field(default_factory=list)
    projects: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    raw_text: str = ""
    word_count: int = 0
    parse_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class ResumeParseError(ValueError):
    """Raised when an uploaded resume cannot be validated or parsed."""


def extract_text_from_pdf_bytes(data: bytes) -> tuple[str, list[str]]:
    """Extract text from PDF bytes using pdfplumber first, falling back to PyPDF2."""
    warnings: list[str] = []
    text_parts: list[str] = []

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                if page_text.strip():
                    text_parts.append(page_text)
    except Exception as exc:
        warnings.append(f"pdfplumber fallback triggered: {exc}")

    if not text_parts:
        try:
            reader = PdfReader(io.BytesIO(data))
            for page in reader.pages:
                page_text = page.extract_text() or ""
                if page_text.strip():
                    text_parts.append(page_text)
        except Exception as exc:
            raise ResumeParseError(f"Unable to read PDF file: {exc}") from exc

    combined = "\n".join(text_parts).strip()
    if not combined:
        raise ResumeParseError(
            "PDF contains no extractable text (it may be scanned or image-only)."
        )
    return combined, warnings


def extract_text_from_docx_bytes(data: bytes) -> tuple[str, list[str]]:
    """Extract paragraph and table text from DOCX bytes using python-docx."""
    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:
        raise ResumeParseError(f"Unable to read DOCX file: {exc}") from exc

    lines: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            lines.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                lines.append(row_text)

    combined = "\n".join(lines).strip()
    if not combined:
        raise ResumeParseError("DOCX document appears to be empty.")
    return combined, []


def extract_text_from_txt_bytes(data: bytes) -> tuple[str, list[str]]:
    """Decode plain-text resume bytes safely with UTF-8/Latin-1 fallback."""
    warnings: list[str] = []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", errors="replace")
        warnings.append("Decoded TXT file using latin-1 fallback.")

    cleaned = text.strip()
    if not cleaned:
        raise ResumeParseError("Text file is empty.")
    return cleaned, warnings


def extract_raw_text(filename: str, data: bytes) -> tuple[str, str, list[str]]:
    """Validate extension/size and extract raw text from PDF, DOCX, or TXT bytes."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_RESUME_EXTENSIONS:
        raise ResumeParseError(
            f"Unsupported file format '{ext}'. Supported formats: PDF, DOCX, TXT."
        )
    if not data:
        raise ResumeParseError(f"File '{filename}' is empty (0 bytes).")
    size_mb = len(data) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise ResumeParseError(
            f"File '{filename}' exceeds {MAX_FILE_SIZE_MB} MB limit ({size_mb:.2f} MB)."
        )

    if ext == ".pdf":
        text, warnings = extract_text_from_pdf_bytes(data)
    elif ext == ".docx":
        text, warnings = extract_text_from_docx_bytes(data)
    else:
        text, warnings = extract_text_from_txt_bytes(data)

    return text, ext.lstrip(".").upper(), warnings


def normalize_skill(skill: str) -> str:
    """Normalize known skill aliases to canonical names."""
    low = skill.strip().lower()
    return SKILL_ALIASES.get(low, low)


def extract_skills(text: str) -> list[str]:
    """Extract normalized technical and domain skills from text via boundary matching."""
    low = text.lower()
    found: list[str] = []
    seen: set[str] = set()

    for skill in ALL_KNOWN_SKILLS:
        # Handle special-character tokens like c++, c#, node.js cleanly
        escaped = re.escape(skill)
        pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
        if re.search(pattern, low):
            canonical = normalize_skill(skill)
            if canonical not in seen:
                seen.add(canonical)
                found.append(canonical)
    return sorted(found)


def extract_email(text: str) -> str:
    match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    return match.group(0) if match else "Not Provided"


def extract_phone(text: str) -> str:
    matches = re.finditer(
        r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?){1,3}\d{4,5}",
        text,
    )
    for match in matches:
        candidate = match.group(0).strip()
        # Avoid matching date ranges like "2020 - 2024"
        if re.search(r"\b20\d{2}\s*[-–]\s*20\d{2}\b", candidate):
            continue
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 13:
            return candidate
    return "Not Provided"


def extract_candidate_name(text: str, filename: str) -> str:
    """Infer candidate name from top resume lines, falling back to filename."""
    skip_words = {
        "resume", "curriculum vitae", "cv", "profile", "summary",
        "objective", "contact", "email", "phone", "address",
    }
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:6]:
        low = line.lower()
        if any(word in low for word in skip_words):
            continue
        if "@" in line or re.search(r"\d{4,}", line) or "http" in low:
            continue
        words = re.findall(r"[A-Za-z][A-Za-z.'-]+", line)
        if 1 < len(words) <= 4 and len(line) <= 50:
            return " ".join(words)

    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    stem = re.sub(r"\bresume\b|\bcv\b", "", stem, flags=re.IGNORECASE).strip()
    return stem.title() if stem else "Unknown Candidate"


def _extract_section_lines(text: str, section_headers: tuple[str, ...]) -> list[str]:
    """Extract bullet/text lines under a matching section heading until the next heading."""
    known_headings = (
        "education", "academic", "qualification", "skills", "technical skills",
        "experience", "work experience", "employment", "internship", "projects",
        "certifications", "achievements", "summary", "objective", "contact",
    )
    lines = [line.strip() for line in text.splitlines()]
    capturing = False
    collected: list[str] = []

    for line in lines:
        if not line:
            continue
        clean_header = re.sub(r"[:\-|]+$", "", line).strip().lower()
        if any(clean_header == h or clean_header.startswith(f"{h} ") for h in section_headers):
            if len(clean_header.split()) <= 4:
                capturing = True
                continue
        elif capturing and any(
            clean_header == h or clean_header.startswith(f"{h}:") for h in known_headings
        ):
            if len(clean_header.split()) <= 4:
                break

        if capturing:
            collected.append(line.lstrip("•-* ").strip())
            if len(collected) >= 10:
                break

    return collected


def extract_education(text: str) -> list[str]:
    """Extract education lines from the Education section or keyword-matched lines."""
    section_lines = _extract_section_lines(
        text, ("education", "academic background", "academic", "qualifications")
    )
    if section_lines:
        return section_lines[:5]

    matched: list[str] = []
    for line in text.splitlines():
        low = line.lower()
        if any(kw in low for kw in EDUCATION_KEYWORDS):
            clean = line.strip().lstrip("•-* ")
            if clean and clean not in matched:
                matched.append(clean)
    return matched[:5]


def extract_experience(text: str) -> tuple[float, list[str]]:
    """Estimate years of experience and extract work/internship summary lines."""
    year_matches = re.findall(
        r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)?",
        text,
        flags=re.IGNORECASE,
    )
    years = max((float(y) for y in year_matches if float(y) <= 40), default=0.0)

    # Fallback: estimate from date ranges such as 2021 - 2024 or 2022 - Present
    if years == 0.0:
        ranges = re.findall(r"(20\d{2})\s*[-–to]+\s*(20\d{2}|present|current)", text, flags=re.IGNORECASE)
        total = 0.0
        for start_str, end_str in ranges:
            start_y = int(start_str)
            end_y = 2026 if end_str.lower() in {"present", "current"} else int(end_str)
            if 0 < end_y - start_y <= 20:
                total += end_y - start_y
        years = round(min(total, 30.0), 1)

    section_lines = _extract_section_lines(
        text, ("experience", "work experience", "employment", "internships", "internship")
    )
    return years, section_lines[:6]


def extract_projects(text: str) -> list[str]:
    """Extract project titles and descriptions from the Projects section."""
    return _extract_section_lines(text, ("projects", "key projects", "academic projects"))[:6]


_CERT_KEYWORDS = (
    "aws certified",
    "microsoft certified",
    "azure",
    "google cloud",
    "gcp certified",
    "tensorflow developer",
    "pmp",
    "scrum master",
    "cka",
    "ckad",
    "ccna",
    "comptia",
    "oracle certified",
    "coursera",
    "udemy",
    "nptel",
    "certified",
    "certification",
)


def extract_certifications(text: str) -> list[str]:
    """Extract certifications and professional credentials from resume text."""
    section_lines = _extract_section_lines(
        text,
        (
            "certifications",
            "certificates",
            "licenses & certifications",
            "licenses and certifications",
            "credentials",
            "awards & certifications",
        ),
    )
    results: list[str] = []
    seen: set[str] = set()
    for line in section_lines:
        clean = line.strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            results.append(clean)

    for line in text.splitlines():
        clean = line.strip().lstrip("•-* ").strip()
        if not clean or len(clean) > 120:
            continue
        low = clean.lower()
        if re.match(r"^(certifications?|certificates?|credentials?)\s*[:\-]?$", low):
            continue
        if any(kw in low for kw in _CERT_KEYWORDS):
            if clean.lower() not in seen:
                seen.add(clean.lower())
                results.append(clean)
        if len(results) >= 8:
            break
    return results[:8]


def mask_pii(value: str, kind: str = "email") -> str:
    """Mask email or phone numbers when privacy mode is enabled."""
    if not value or value == "Not Provided":
        return value
    if kind == "email" and "@" in value:
        local, domain = value.split("@", 1)
        masked_local = local[0] + "***" if len(local) > 1 else "***"
        return f"{masked_local}@{domain}"
    if kind == "phone":
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 4:
            return f"******{digits[-4:]}"
    return "******"


def parse_resume_bytes(filename: str, data: bytes) -> ParsedResume:
    """Parse uploaded resume bytes into a structured ParsedResume object."""
    raw_text, file_type, warnings = extract_raw_text(filename, data)
    digest = hashlib.sha256(f"{filename}:{len(data)}".encode("utf-8")).hexdigest()[:10]
    resume_id = f"RES-{digest.upper()}"

    candidate_name = extract_candidate_name(raw_text, filename)
    email = extract_email(raw_text)
    phone = extract_phone(raw_text)
    education = extract_education(raw_text)
    skills = extract_skills(raw_text)
    exp_years, exp_summary = extract_experience(raw_text)
    projects = extract_projects(raw_text)
    certifications = extract_certifications(raw_text)

    if not skills:
        warnings.append("No predefined technical skills matched; check raw text or expand taxonomy.")

    return ParsedResume(
        resume_id=resume_id,
        filename=filename,
        file_type=file_type,
        candidate_name=candidate_name,
        email=email,
        phone=phone,
        education=education,
        skills=skills,
        experience_years=exp_years,
        experience_summary=exp_summary,
        projects=projects,
        certifications=certifications,
        raw_text=raw_text,
        word_count=len(raw_text.split()),
        parse_warnings=warnings,
    )


def parse_resume_file(path: Path | str) -> ParsedResume:
    """Convenience wrapper to parse a resume from disk."""
    file_path = Path(path)
    if not file_path.exists():
        raise ResumeParseError(f"File not found: {file_path}")
    return parse_resume_bytes(file_path.name, file_path.read_bytes())


def read_uploaded_stream(uploaded_file: BinaryIO, filename: str) -> ParsedResume:
    """Read a file-like object (e.g., Streamlit UploadedFile) and parse it."""
    data = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    return parse_resume_bytes(filename, data)
