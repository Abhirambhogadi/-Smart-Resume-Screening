"""Tests for Module 1: Resume Upload, Multi-Format Parsing, and Information Extraction."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import SAMPLE_RESUMES_DIR
from src.parser import (
    ResumeParseError,
    mask_pii,
    parse_resume_bytes,
    parse_resume_file,
)


def test_parse_txt_resume_bytes() -> None:
    content = b"""Ananya Rao
Email: ananya.rao@example.com | Phone: +91 98765 43210

EDUCATION
B.Tech in Computer Science, NIT Trichy (2020 - 2024)

SKILLS
Python, Scikit-learn, NLTK, TF-IDF, Cosine Similarity, Streamlit, Git

EXPERIENCE
ML Intern - 1.5 years of experience in NLP and predictive modeling.

PROJECTS
Smart Resume Screening System: Automated PDF/DOCX resume ranking using TF-IDF.
"""
    parsed = parse_resume_bytes("ananya_rao.txt", content)
    assert parsed.candidate_name == "Ananya Rao"
    assert parsed.email == "ananya.rao@example.com"
    assert "98765" in parsed.phone
    assert parsed.file_type == "TXT"
    assert "python" in parsed.skills
    assert "scikit-learn" in parsed.skills
    assert "tf-idf" in parsed.skills
    assert parsed.experience_years >= 1.5
    assert any("B.Tech" in e for e in parsed.education)
    assert any("Smart Resume Screening" in p for p in parsed.projects)


def test_parse_generated_sample_resumes_all_formats() -> None:
    sample_files = sorted(SAMPLE_RESUMES_DIR.glob("*"))
    assert len(sample_files) >= 6
    formats_seen = set()
    for path in sample_files:
        if path.suffix.lower() in {".pdf", ".docx", ".txt"}:
            parsed = parse_resume_file(path)
            formats_seen.add(parsed.file_type)
            assert parsed.word_count > 30
            assert len(parsed.skills) > 0
            assert parsed.candidate_name != "Unknown Candidate"
    assert {"PDF", "DOCX", "TXT"}.issubset(formats_seen)


def test_invalid_file_handling() -> None:
    with pytest.raises(ResumeParseError, match="Unsupported file format"):
        parse_resume_bytes("bad_resume.exe", b"binary")

    with pytest.raises(ResumeParseError, match="empty"):
        parse_resume_bytes("empty.txt", b"")

    with pytest.raises(ResumeParseError, match="Unable to read PDF"):
        parse_resume_bytes("corrupt.pdf", b"%PDF-not-a-valid-pdf")


def test_pii_masking() -> None:
    assert mask_pii("aarav.sharma@example.com", "email") == "a***@example.com"
    assert mask_pii("+91 98765 43210", "phone") == "******3210"
    assert mask_pii("Not Provided", "email") == "Not Provided"
