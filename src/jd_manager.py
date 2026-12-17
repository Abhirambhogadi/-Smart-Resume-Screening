"""Module 2: Job Description Management and Requirement Extraction."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from src.parser import extract_education, extract_skills, normalize_skill
from src.preprocessor import TextPreprocessor


@dataclass
class JobDescription:
    """Structured job description record aligned with report Data Description."""

    job_title: str
    raw_text: str
    required_skills: list[str] = field(default_factory=list)
    qualifications: list[str] = field(default_factory=list)
    min_experience_years: float = 0.0
    important_keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def extract_min_experience(text: str) -> float:
    """Extract required years of experience from a job description."""
    matches = re.findall(
        r"(?:minimum|min\.?|at\s+least)?\s*(\d+(?:\.\d+)?)\+?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)",
        text,
        flags=re.IGNORECASE,
    )
    valid = [float(m) for m in matches if float(m) <= 25]
    return min(valid) if valid else 0.0


def extract_important_keywords(text: str, preprocessor: TextPreprocessor, top_n: int = 15) -> list[str]:
    """Extract most frequent meaningful keywords after NLP preprocessing."""
    result = preprocessor.preprocess(text)
    counts: dict[str, int] = {}
    for tok in result.lemmatized_tokens:
        if len(tok) > 2:
            counts[tok] = counts.get(tok, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [word for word, _ in ranked[:top_n]]


def parse_job_description(
    raw_text: str,
    job_title: str = "",
    custom_required_skills: list[str] | None = None,
    min_experience_override: float | None = None,
    preprocessor: TextPreprocessor | None = None,
) -> JobDescription:
    """Validate and structure a job description and extract skills, qualifications, and keywords."""
    cleaned_raw = (raw_text or "").strip()
    if len(cleaned_raw) < 20:
        raise ValueError("Job description must contain at least 20 characters.")

    prep = preprocessor or TextPreprocessor()

    inferred_title = job_title.strip()
    if not inferred_title:
        first_line = next((ln.strip() for ln in cleaned_raw.splitlines() if ln.strip()), "Target Role")
        inferred_title = re.sub(r"^job\s*title\s*[:\-]\s*", "", first_line, flags=re.IGNORECASE)[:80]

    extracted_skills = extract_skills(cleaned_raw)
    if custom_required_skills:
        merged = {normalize_skill(s) for s in extracted_skills} | {
            normalize_skill(s) for s in custom_required_skills if s.strip()
        }
        required_skills = sorted(merged)
    else:
        required_skills = extracted_skills

    qualifications = extract_education(cleaned_raw)
    min_exp = (
        float(min_experience_override)
        if min_experience_override is not None and min_experience_override >= 0
        else extract_min_experience(cleaned_raw)
    )
    keywords = extract_important_keywords(cleaned_raw, prep)

    return JobDescription(
        job_title=inferred_title,
        raw_text=cleaned_raw,
        required_skills=required_skills,
        qualifications=qualifications,
        min_experience_years=min_exp,
        important_keywords=keywords,
    )
