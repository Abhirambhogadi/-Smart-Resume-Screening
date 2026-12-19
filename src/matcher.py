"""Modules 5 & 8: Cosine Similarity Matching, Candidate Ranking, and Skill Gap Analysis."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from src.jd_manager import JobDescription
from src.parser import ParsedResume
from src.recruitment import (
    build_skill_gap_detail,
    check_candidate_eligibility,
    compute_job_match_breakdown,
    evaluate_resume_quality,
)


@dataclass
class CandidateMatchResult:
    """Combined matching, ranking, and skill-gap analysis output for a candidate."""

    rank: int
    resume_id: str
    candidate_name: str
    filename: str
    cosine_similarity_raw: float
    similarity_score_pct: float
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    extra_skills: list[str] = field(default_factory=list)
    skill_match_pct: float = 0.0
    combined_match_pct: float = 0.0
    experience_years: float = 0.0
    required_experience_years: float = 0.0
    experience_gap_note: str = ""
    qualification_match_note: str = ""
    ai_advisory_label: str = "Review Recommended"
    human_review_status: str = "Pending Review"
    reviewer_notes: str = ""
    top_tfidf_terms: list[tuple[str, float]] = field(default_factory=list)
    job_match_score_pct: float = 0.0
    resume_quality_pct: float = 0.0
    quality_grade: str = ""
    eligibility_status: str = "NEEDS MANUAL REVIEW"
    eligibility_reasons: list[str] = field(default_factory=list)
    eligibility_checks: list[dict[str, str]] = field(default_factory=list)
    missing_preferred_skills: list[str] = field(default_factory=list)
    matched_preferred_skills: list[str] = field(default_factory=list)
    skill_gap_suggestions: list[str] = field(default_factory=list)
    score_breakdown: dict = field(default_factory=dict)
    quality_breakdown: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _compute_qualification_note(resume: ParsedResume, jd: JobDescription) -> str:
    if not jd.qualifications:
        return "No explicit qualification requirement parsed from JD"
    if not resume.education:
        return "Education details not clearly detected; verify manually"
    resume_edu_text = " ".join(resume.education).lower()
    jd_edu_text = " ".join(jd.qualifications).lower()
    overlap_tokens = [
        tok
        for tok in ("b.tech", "b.e", "b.sc", "bca", "m.tech", "m.sc", "mca", "phd", "computer science", "data science", "ai")
        if tok in resume_edu_text and tok in jd_edu_text
    ]
    if overlap_tokens:
        return f"Aligned ({', '.join(sorted(set(overlap_tokens)))})"
    return "Different degree/domain wording detected; review academic section"


def _compute_experience_note(candidate_exp: float, required_exp: float) -> str:
    if required_exp <= 0:
        return f"{candidate_exp:.1f} yrs detected (no minimum specified in JD)"
    diff = round(candidate_exp - required_exp, 1)
    if diff >= 0:
        return f"Meets/exceeds requirement ({candidate_exp:.1f} vs {required_exp:.1f} yrs)"
    return f"Below listed threshold by {abs(diff):.1f} yrs ({candidate_exp:.1f} vs {required_exp:.1f} yrs) — check internships/projects"


def _advisory_recommendation(similarity_pct: float, skill_pct: float) -> str:
    """
    Generate an advisory label without ever auto-rejecting a candidate.
    Fairness guardrail: AI provides triage priority; humans make all selection decisions.
    """
    composite = 0.6 * similarity_pct + 0.4 * skill_pct
    if composite >= 60.0 or (similarity_pct >= 50.0 and skill_pct >= 65.0):
        return "Strong Fit (Recommend Shortlist)"
    if composite >= 35.0 or skill_pct >= 40.0:
        return "Moderate Fit (Human Review)"
    return "Needs Manual Review (Potential Non-Standard Phrasing)"


def rank_candidates(
    jd: JobDescription,
    resumes: list[ParsedResume],
    tfidf_matrix,
    resume_top_terms: list[list[tuple[str, float]]],
    existing_overrides: dict[str, dict] | None = None,
) -> list[CandidateMatchResult]:
    """
    Calculate cosine similarity between JD vector (row 0) and resume vectors (rows 1..N),
    perform skill-gap analysis, and sort candidates descending by matching score.
    """
    if not resumes:
        return []

    raw_scores = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()
    required_set = set(jd.required_skills)
    overrides = existing_overrides or {}

    unsorted_results: list[CandidateMatchResult] = []
    for idx, resume in enumerate(resumes):
        raw_sim = float(np.clip(raw_scores[idx], 0.0, 1.0))
        sim_pct = round(raw_sim * 100.0, 2)

        candidate_set = set(resume.skills)
        if required_set:
            matched = sorted(required_set & candidate_set)
            missing = sorted(required_set - candidate_set)
            extra = sorted(candidate_set - required_set)
            skill_pct = round((len(matched) / len(required_set)) * 100.0, 2)
        else:
            matched = sorted(candidate_set)
            missing = []
            extra = []
            skill_pct = 100.0 if candidate_set else 0.0

        combined_pct = round(0.65 * sim_pct + 0.35 * skill_pct, 2)
        override = overrides.get(resume.resume_id, {})

        match_breakdown = compute_job_match_breakdown(resume, jd, sim_pct, skill_pct)
        quality_eval = evaluate_resume_quality(resume)
        eligibility_eval = check_candidate_eligibility(resume, jd)
        gap_detail = build_skill_gap_detail(resume, jd)

        unsorted_results.append(
            CandidateMatchResult(
                rank=0,
                resume_id=resume.resume_id,
                candidate_name=resume.candidate_name,
                filename=resume.filename,
                cosine_similarity_raw=round(raw_sim, 4),
                similarity_score_pct=sim_pct,
                matched_skills=matched,
                missing_skills=missing,
                extra_skills=extra,
                skill_match_pct=skill_pct,
                combined_match_pct=combined_pct,
                experience_years=resume.experience_years,
                required_experience_years=jd.min_experience_years,
                experience_gap_note=_compute_experience_note(
                    resume.experience_years, jd.min_experience_years
                ),
                qualification_match_note=_compute_qualification_note(resume, jd),
                ai_advisory_label=_advisory_recommendation(sim_pct, skill_pct),
                human_review_status=override.get("status", "Pending Review"),
                reviewer_notes=override.get("notes", ""),
                top_tfidf_terms=resume_top_terms[idx] if idx < len(resume_top_terms) else [],
                job_match_score_pct=match_breakdown["job_match_score_pct"],
                resume_quality_pct=quality_eval["quality_score_pct"],
                quality_grade=quality_eval["quality_grade"],
                eligibility_status=eligibility_eval["eligibility_status"],
                eligibility_reasons=eligibility_eval["reasons"],
                eligibility_checks=eligibility_eval["checks"],
                missing_preferred_skills=gap_detail["missing_preferred_skills"],
                matched_preferred_skills=gap_detail["matched_preferred_skills"],
                skill_gap_suggestions=gap_detail["suggestions"],
                score_breakdown=match_breakdown,
                quality_breakdown=quality_eval,
            )
        )

    # Sort descending primarily by Cosine Similarity % (per report ranking spec), then skill match %
    sorted_results = sorted(
        unsorted_results,
        key=lambda item: (-item.similarity_score_pct, -item.skill_match_pct, item.candidate_name),
    )
    for rank_idx, item in enumerate(sorted_results, start=1):
        item.rank = rank_idx

    return sorted_results
