"""Module 2: Job Description Management and Requirement Extraction."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from src.parser import extract_education, extract_skills, normalize_skill
from src.preprocessor import TextPreprocessor


@dataclass
class JobDescription:
    """Structured job description record aligned with report Data Description & recruitment fields."""

    job_title: str
    raw_text: str
    required_skills: list[str] = field(default_factory=list)
    qualifications: list[str] = field(default_factory=list)
    min_experience_years: float = 0.0
    important_keywords: list[str] = field(default_factory=list)
    company_name: str = ""
    preferred_skills: list[str] = field(default_factory=list)
    min_education: str = "Any"
    required_certifications: list[str] = field(default_factory=list)
    job_location: str = ""
    employment_type: str = "Full-time"
    salary_range: str = ""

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


def infer_min_education_level(qualifications: list[str], raw_text: str = "") -> str:
    """Infer standardized minimum education level from extracted qualifications/text."""
    combined = f"{' '.join(qualifications)} {raw_text}".lower()
    if any(tok in combined for tok in ("ph.d", "phd", "doctorate")):
        return "PhD"
    if any(tok in combined for tok in ("m.tech", "m.sc", "mca", "mba", "master's", "masters", "master of")):
        return "Master's"
    if any(
        tok in combined
        for tok in (
            "b.tech",
            "b.e",
            "b.sc",
            "bca",
            "bachelor's",
            "bachelors",
            "bachelor of",
            "undergraduate",
            "graduate degree",
        )
    ):
        return "Bachelor's"
    if "diploma" in combined:
        return "Diploma"
    return "Any"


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
    company_name: str = "",
    preferred_skills: list[str] | None = None,
    min_education: str = "",
    required_certifications: list[str] | None = None,
    job_location: str = "",
    employment_type: str = "Full-time",
    salary_range: str = "",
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

    pref_normalized = sorted(
        {
            normalize_skill(s)
            for s in (preferred_skills or [])
            if s.strip() and normalize_skill(s) not in set(required_skills)
        }
    )

    qualifications = extract_education(cleaned_raw)
    min_exp = (
        float(min_experience_override)
        if min_experience_override is not None and min_experience_override >= 0
        else extract_min_experience(cleaned_raw)
    )
    resolved_edu = min_education.strip() if min_education and min_education.strip() else infer_min_education_level(
        qualifications, cleaned_raw
    )
    clean_certs = [c.strip() for c in (required_certifications or []) if c.strip()]
    keywords = extract_important_keywords(cleaned_raw, prep)

    return JobDescription(
        job_title=inferred_title,
        raw_text=cleaned_raw,
        required_skills=required_skills,
        qualifications=qualifications,
        min_experience_years=min_exp,
        important_keywords=keywords,
        company_name=company_name.strip(),
        preferred_skills=pref_normalized,
        min_education=resolved_edu,
        required_certifications=clean_certs,
        job_location=job_location.strip(),
        employment_type=employment_type.strip() or "Full-time",
        salary_range=salary_range.strip(),
    )
