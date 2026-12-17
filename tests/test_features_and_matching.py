"""Tests for Modules 2, 4, 5, 8: JD Parsing, TF-IDF, Cosine Similarity, Ranking, and Skill Gap."""

from __future__ import annotations

import pytest

from src.feature_extractor import extract_tfidf_features
from src.jd_manager import parse_job_description
from src.matcher import rank_candidates
from src.parser import parse_resume_bytes
from src.preprocessor import TextPreprocessor


def test_tfidf_cosine_similarity_ranking_and_skill_gap() -> None:
    prep = TextPreprocessor()
    jd_text = """
    Job Title: Machine Learning & NLP Engineer
    Required Skills: Python, Scikit-learn, NLTK, TF-IDF, Cosine Similarity, Logistic Regression, Streamlit.
    Qualification: B.Tech in Computer Science.
    Minimum 1 year of experience.
    """
    jd = parse_job_description(jd_text, preprocessor=prep)
    assert "python" in jd.required_skills
    assert "tf-idf" in jd.required_skills
    assert jd.min_experience_years == 1.0

    r_high = parse_resume_bytes(
        "strong_ml.txt",
        b"""Riya Patel
        Email: riya@example.com
        B.Tech in Computer Science
        Skills: Python, Scikit-learn, NLTK, TF-IDF, Cosine Similarity, Logistic Regression, Streamlit
        Experience: 2 years building NLP resume screening pipelines with TF-IDF and Logistic Regression.
        """,
    )
    r_low = parse_resume_bytes(
        "frontend_only.txt",
        b"""Karan Mehta
        Email: karan@example.com
        B.Sc in Design
        Skills: HTML, CSS, JavaScript, React, Figma
        Experience: 2 years building responsive marketing websites and landing pages.
        """,
    )

    jd_proc = prep.preprocess(jd.raw_text).processed_text
    res_procs = [prep.preprocess(r.raw_text).processed_text for r in (r_high, r_low)]

    features = extract_tfidf_features(jd_proc, res_procs)
    assert features.matrix.shape[0] == 3  # 1 JD + 2 resumes
    assert len(features.jd_top_terms) > 0

    ranked = rank_candidates(jd, [r_high, r_low], features.matrix, features.resume_top_terms)
    assert len(ranked) == 2
    assert ranked[0].rank == 1
    assert ranked[0].candidate_name == "Riya Patel"
    assert ranked[0].similarity_score_pct > ranked[1].similarity_score_pct
    assert ranked[0].skill_match_pct > ranked[1].skill_match_pct
    assert "python" in ranked[0].matched_skills
    assert "python" in ranked[1].missing_skills
    assert "Auto-Reject" not in ranked[1].ai_advisory_label


def test_jd_validation_error() -> None:
    with pytest.raises(ValueError, match="at least 20 characters"):
        parse_job_description("Too short")
