"""Modules 2, 4, 5 & 6: Resume Quality, Match Breakdown, Eligibility Checker, Skill Gap & Top-5 Job Recommender."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.jd_manager import JobDescription, infer_min_education_level
from src.parser import ParsedResume, normalize_skill
from src.preprocessor import TextPreprocessor

ELIGIBLE = "ELIGIBLE"
NOT_ELIGIBLE = "NOT ELIGIBLE"
NEEDS_MANUAL_REVIEW = "NEEDS MANUAL REVIEW"

_EDU_RANK = {
    "any": 0,
    "diploma": 1,
    "bachelor's": 2,
    "bachelors": 2,
    "bachelor": 2,
    "master's": 3,
    "masters": 3,
    "master": 3,
    "phd": 4,
    "doctorate": 4,
}


def detect_education_level(education_lines: list[str], raw_text: str = "") -> tuple[int, str]:
    """Detect highest standardized education rank (0..4) and label from extracted education."""
    combined = f"{' '.join(education_lines)}".lower()
    if not combined.strip():
        combined = raw_text.lower()
    if not combined.strip():
        return 0, "Not Extracted"

    if re.search(r"\b(?:ph\.?d|doctorate|doctoral)\b", combined):
        return 4, "PhD"
    if re.search(r"\b(?:m\.?tech|m\.?e\.|m\.?sc|mca|mba|master(?:'s|s)?|post\s*graduate)\b", combined):
        return 3, "Master's"
    if re.search(r"\b(?:b\.?tech|b\.?e\.?|b\.?sc|bca|bba|b\.?com|bachelor(?:'s|s)?|undergraduate)\b", combined):
        return 2, "Bachelor's"
    if re.search(r"\bdiploma\b", combined):
        return 1, "Diploma"
    if education_lines:
        return 2, "Degree Mentioned (Unclassified)"
    return 0, "Not Extracted"


def _normalize_edu_requirement(min_education: str, jd: JobDescription | None = None) -> tuple[int, str]:
    raw = (min_education or "").strip()
    if not raw and jd is not None:
        raw = jd.min_education or infer_min_education_level(jd.qualifications, jd.raw_text)
    low = raw.lower().strip()
    if not low or low in {"any", "none", "not specified"}:
        return 0, "Any"
    for key, rank in _EDU_RANK.items():
        if key in low:
            label = {1: "Diploma", 2: "Bachelor's", 3: "Master's", 4: "PhD"}.get(rank, raw)
            return rank, label
    return 2, raw


def _match_certification(required_cert: str, candidate_certs: list[str], raw_text: str) -> bool:
    req_low = required_cert.strip().lower()
    if not req_low:
        return True
    haystack_list = [c.lower() for c in candidate_certs]
    if any(req_low in c or c in req_low for c in haystack_list):
        return True
    if req_low in raw_text.lower():
        return True
    # Token overlap fallback for slight phrasing variations (e.g. "AWS Solutions Architect")
    req_tokens = {t for t in re.findall(r"[a-z0-9+.#-]+", req_low) if len(t) > 2 and t not in {"certified", "certificate", "certification"}}
    if not req_tokens:
        return False
    for c in haystack_list:
        c_tokens = set(re.findall(r"[a-z0-9+.#-]+", c))
        if len(req_tokens & c_tokens) >= max(1, min(len(req_tokens), 2)):
            return True
    return False


def evaluate_resume_quality(resume: ParsedResume) -> dict[str, Any]:
    """Evaluate general resume quality (0-100) strictly from extracted resume structure and content."""
    sections: list[dict[str, Any]] = []
    tips: list[str] = []

    # 1. Contact & Identity Completeness (20 pts)
    contact_pts = 0
    if resume.candidate_name and resume.candidate_name != "Unknown Candidate":
        contact_pts += 8
    else:
        tips.append("Include your full name clearly on the first line of the resume.")
    if resume.email and resume.email != "Not Provided":
        contact_pts += 6
    else:
        tips.append("Add a professional email address so recruiters can reach you.")
    if resume.phone and resume.phone != "Not Provided":
        contact_pts += 6
    else:
        tips.append("Add a reachable phone number in standard format.")
    sections.append(
        {
            "criterion": "Contact & Identity",
            "score": contact_pts,
            "max_score": 20,
            "explanation": f"Name: {resume.candidate_name}; Email: {'Present' if resume.email != 'Not Provided' else 'Missing'}; Phone: {'Present' if resume.phone != 'Not Provided' else 'Missing'}.",
        }
    )

    # 2. Skills Clarity & Breadth (25 pts)
    n_skills = len(resume.skills)
    skill_pts = min(25, round((min(n_skills, 10) / 10.0) * 25))
    if n_skills < 5:
        tips.append("List core technical skills in a dedicated 'Skills' section using industry-standard keywords.")
    sections.append(
        {
            "criterion": "Technical Skills Breadth",
            "score": skill_pts,
            "max_score": 25,
            "explanation": f"Detected {n_skills} normalized technical skill(s) in standard taxonomy.",
        }
    )

    # 3. Experience & Quantified Impact (20 pts)
    has_exp_bullets = len(resume.experience_summary) > 0
    has_numbers = bool(re.search(r"\b\d+(?:\.\d+)?%|\b\d+\+\b|\b(?:reduced|improved|built|deployed|designed|led)\b", resume.raw_text, flags=re.IGNORECASE))
    exp_pts = 0
    if resume.experience_years > 0:
        exp_pts += 10
    elif has_exp_bullets:
        exp_pts += 6
    if has_exp_bullets:
        exp_pts += 5
    if has_numbers:
        exp_pts += 5
    if exp_pts < 15:
        tips.append("Quantify experience with timelines (e.g., 2023-2025) and measurable achievements.")
    sections.append(
        {
            "criterion": "Experience & Impact Signals",
            "score": exp_pts,
            "max_score": 20,
            "explanation": f"{resume.experience_years:.1f} yrs parsed, {len(resume.experience_summary)} experience line(s), measurable impact cues {'found' if has_numbers else 'limited'}.",
        }
    )

    # 4. Education Section (15 pts)
    edu_pts = 15 if len(resume.education) >= 1 else 0
    if edu_pts == 0:
        tips.append("Add a clear 'Education' heading with degree, institution, and graduation year.")
    sections.append(
        {
            "criterion": "Education Documentation",
            "score": edu_pts,
            "max_score": 15,
            "explanation": f"{len(resume.education)} education detail(s) extracted." if resume.education else "No explicit education section detected.",
        }
    )

    # 5. Projects & Certifications (10 pts)
    proj_pts = 6 if resume.projects else 0
    cert_pts = 4 if resume.certifications else 0
    if not resume.projects:
        tips.append("Include 2-3 key technical projects describing tools, architecture, and outcomes.")
    if not resume.certifications:
        tips.append("List relevant certifications or verified technical credentials if applicable.")
    sections.append(
        {
            "criterion": "Projects & Certifications",
            "score": proj_pts + cert_pts,
            "max_score": 10,
            "explanation": f"{len(resume.projects)} project item(s) and {len(resume.certifications)} certification(s) detected.",
        }
    )

    # 6. Structure & Content Depth (10 pts)
    wc = resume.word_count or len(resume.raw_text.split())
    if 180 <= wc <= 1200:
        depth_pts = 10
    elif 90 <= wc < 180 or 1200 < wc <= 1800:
        depth_pts = 7
    elif wc > 0:
        depth_pts = 4
        tips.append("Aim for concise, well-structured resume content (roughly 200-900 words).")
    else:
        depth_pts = 0
    sections.append(
        {
            "criterion": "Content Length & Structure",
            "score": depth_pts,
            "max_score": 10,
            "explanation": f"{wc} total extracted words; {'healthy detail level' if depth_pts >= 8 else 'check resume length/formatting'}.",
        }
    )

    total = max(0, min(100, sum(s["score"] for s in sections)))
    if total >= 85:
        grade = "Excellent"
    elif total >= 70:
        grade = "Strong"
    elif total >= 50:
        grade = "Moderate"
    else:
        grade = "Needs Improvement"

    return {
        "quality_score_pct": round(float(total), 2),
        "quality_grade": grade,
        "section_scores": sections,
        "improvement_tips": tips,
    }


def compute_job_match_breakdown(
    resume: ParsedResume,
    jd: JobDescription,
    similarity_score_pct: float,
    skill_match_pct: float,
) -> dict[str, Any]:
    """Compute explainable 0-100 Job-Match score distinct from general resume quality."""
    required_set = {normalize_skill(s) for s in jd.required_skills if s.strip()}
    preferred_set = {normalize_skill(s) for s in getattr(jd, "preferred_skills", []) if s.strip()} - required_set
    cand_set = {normalize_skill(s) for s in resume.skills if s.strip()}

    matched_pref = sorted(preferred_set & cand_set)
    pref_pct = (
        round((len(matched_pref) / len(preferred_set)) * 100.0, 2)
        if preferred_set
        else skill_match_pct
    )

    # Experience fit (0-100)
    req_exp = float(jd.min_experience_years or 0.0)
    if req_exp <= 0:
        exp_pct = 100.0 if (resume.experience_years > 0 or resume.experience_summary) else 75.0
        exp_note = f"{resume.experience_years:.1f} yrs detected (no minimum threshold required)."
    elif resume.experience_years >= req_exp:
        exp_pct = 100.0
        exp_note = f"Meets/exceeds {req_exp:.1f} yr requirement ({resume.experience_years:.1f} yrs)."
    elif resume.experience_years > 0:
        exp_pct = round(max(15.0, (resume.experience_years / req_exp) * 100.0), 2)
        exp_note = f"{resume.experience_years:.1f} yrs vs {req_exp:.1f} yrs required."
    else:
        exp_pct = 30.0 if resume.experience_summary else 0.0
        exp_note = f"No explicit years parsed vs {req_exp:.1f} yrs required."

    # Education fit (0-100)
    req_edu_rank, req_edu_label = _normalize_edu_requirement(getattr(jd, "min_education", ""), jd=jd)
    cand_edu_rank, cand_edu_label = detect_education_level(resume.education, resume.raw_text)
    if req_edu_rank == 0:
        edu_pct = 100.0 if resume.education else 75.0
        edu_note = f"{cand_edu_label} detected (no strict degree tier mandated)."
    elif cand_edu_rank == 0:
        edu_pct = 40.0
        edu_note = f"Education tier could not be parsed cleanly against {req_edu_label} requirement."
    elif cand_edu_rank >= req_edu_rank:
        edu_pct = 100.0
        edu_note = f"{cand_edu_label} satisfies {req_edu_label} requirement."
    else:
        edu_pct = round(max(25.0, (cand_edu_rank / req_edu_rank) * 100.0), 2)
        edu_note = f"{cand_edu_label} is below {req_edu_label} requirement."

    # Certifications / Preferred bonus (0-100)
    req_certs = [c for c in getattr(jd, "required_certifications", []) if c.strip()]
    if req_certs:
        matched_certs = [c for c in req_certs if _match_certification(c, resume.certifications, resume.raw_text)]
        cert_pct = round((len(matched_certs) / len(req_certs)) * 100.0, 2)
        pref_or_cert_pct = round(0.5 * pref_pct + 0.5 * cert_pct, 2)
        pref_cert_note = f"Matched {len(matched_pref)}/{len(preferred_set)} preferred skills and {len(matched_certs)}/{len(req_certs)} certifications."
    else:
        cert_pct = 100.0 if resume.certifications else 70.0
        pref_or_cert_pct = pref_pct
        pref_cert_note = (
            f"Matched {len(matched_pref)}/{len(preferred_set)} preferred skills."
            if preferred_set
            else "No preferred-only skills beyond required list; aligned via required skills."
        )

    weighted_match = round(
        min(
            100.0,
            0.40 * similarity_score_pct
            + 0.25 * skill_match_pct
            + 0.15 * exp_pct
            + 0.10 * edu_pct
            + 0.10 * pref_or_cert_pct,
        ),
        2,
    )

    components = [
        {
            "factor": "TF-IDF Cosine Similarity",
            "weight_pct": 40,
            "score_pct": round(similarity_score_pct, 2),
            "explanation": "Semantic & keyword overlap between full resume text and job description.",
        },
        {
            "factor": "Mandatory / Required Skills",
            "weight_pct": 25,
            "score_pct": round(skill_match_pct, 2),
            "explanation": f"{len(required_set & cand_set)} of {len(required_set)} required technical skills matched." if required_set else "No mandatory skills constrained.",
        },
        {
            "factor": "Experience Alignment",
            "weight_pct": 15,
            "score_pct": round(exp_pct, 2),
            "explanation": exp_note,
        },
        {
            "factor": "Education & Qualifications",
            "weight_pct": 10,
            "score_pct": round(edu_pct, 2),
            "explanation": edu_note,
        },
        {
            "factor": "Preferred Skills & Certifications",
            "weight_pct": 10,
            "score_pct": round(pref_or_cert_pct, 2),
            "explanation": pref_cert_note,
        },
    ]

    return {
        "job_match_score_pct": weighted_match,
        "tfidf_similarity_pct": round(similarity_score_pct, 2),
        "required_skills_pct": round(skill_match_pct, 2),
        "preferred_skills_pct": round(pref_pct, 2),
        "experience_score_pct": round(exp_pct, 2),
        "education_score_pct": round(edu_pct, 2),
        "certification_score_pct": round(cert_pct, 2),
        "components": components,
    }


def check_candidate_eligibility(resume: ParsedResume, jd: JobDescription) -> dict[str, Any]:
    """Evaluate mandatory eligibility independently of match score.

    Fairness guardrail: never auto-reject when required details are missing/unextracted;
    such candidates are flagged as NEEDS MANUAL REVIEW.
    """
    checks: list[dict[str, str]] = []
    fail_reasons: list[str] = []
    review_reasons: list[str] = []

    # 1. Education Check
    req_edu_rank, req_edu_label = _normalize_edu_requirement(getattr(jd, "min_education", ""), jd=jd)
    cand_edu_rank, cand_edu_label = detect_education_level(resume.education, resume.raw_text)
    if req_edu_rank == 0:
        checks.append(
            {
                "criterion": "Required Education",
                "requirement": "No minimum tier specified",
                "candidate_value": cand_edu_label,
                "outcome": "NOT_REQUIRED",
                "reason": "Job requirement does not enforce a strict degree tier.",
            }
        )
    elif not resume.education or cand_edu_rank == 0:
        msg = f"Education could not be reliably extracted to verify {req_edu_label} requirement."
        review_reasons.append(msg)
        checks.append(
            {
                "criterion": "Required Education",
                "requirement": req_edu_label,
                "candidate_value": "Not Extracted",
                "outcome": "MANUAL_REVIEW",
                "reason": msg,
            }
        )
    elif cand_edu_rank >= req_edu_rank:
        checks.append(
            {
                "criterion": "Required Education",
                "requirement": req_edu_label,
                "candidate_value": cand_edu_label,
                "outcome": "PASS",
                "reason": f"Candidate degree ({cand_edu_label}) meets or exceeds {req_edu_label}.",
            }
        )
    else:
        msg = f"Highest extracted qualification ({cand_edu_label}) is below required {req_edu_label}."
        fail_reasons.append(msg)
        checks.append(
            {
                "criterion": "Required Education",
                "requirement": req_edu_label,
                "candidate_value": cand_edu_label,
                "outcome": "FAIL",
                "reason": msg,
            }
        )

    # 2. Minimum Experience Check
    req_exp = float(jd.min_experience_years or 0.0)
    if req_exp <= 0:
        checks.append(
            {
                "criterion": "Minimum Experience",
                "requirement": "0+ years",
                "candidate_value": f"{resume.experience_years:.1f} yrs",
                "outcome": "NOT_REQUIRED",
                "reason": "No minimum years of experience specified.",
            }
        )
    elif resume.experience_years >= req_exp:
        checks.append(
            {
                "criterion": "Minimum Experience",
                "requirement": f"{req_exp:.1f}+ yrs",
                "candidate_value": f"{resume.experience_years:.1f} yrs",
                "outcome": "PASS",
                "reason": f"Extracted experience ({resume.experience_years:.1f} yrs) meets {req_exp:.1f} yr threshold.",
            }
        )
    elif resume.experience_years == 0.0 and not resume.experience_summary:
        msg = f"Work experience duration could not be extracted to verify {req_exp:.1f}+ years."
        review_reasons.append(msg)
        checks.append(
            {
                "criterion": "Minimum Experience",
                "requirement": f"{req_exp:.1f}+ yrs",
                "candidate_value": "Not Extracted",
                "outcome": "MANUAL_REVIEW",
                "reason": msg,
            }
        )
    elif resume.experience_years == 0.0 and resume.experience_summary:
        msg = f"Experience narrative present without explicit year count; manually verify {req_exp:.1f}+ yrs."
        review_reasons.append(msg)
        checks.append(
            {
                "criterion": "Minimum Experience",
                "requirement": f"{req_exp:.1f}+ yrs",
                "candidate_value": "Narrative Only",
                "outcome": "MANUAL_REVIEW",
                "reason": msg,
            }
        )
    else:
        msg = f"Extracted experience ({resume.experience_years:.1f} yrs) is below required {req_exp:.1f} yrs."
        fail_reasons.append(msg)
        checks.append(
            {
                "criterion": "Minimum Experience",
                "requirement": f"{req_exp:.1f}+ yrs",
                "candidate_value": f"{resume.experience_years:.1f} yrs",
                "outcome": "FAIL",
                "reason": msg,
            }
        )

    # 3. Mandatory Skills Check
    required_set = {normalize_skill(s) for s in jd.required_skills if s.strip()}
    cand_set = {normalize_skill(s) for s in resume.skills if s.strip()}
    has_skills_heading = bool(re.search(r"(?im)^\s*(?:technical\s+)?skills\b", resume.raw_text))
    if not required_set:
        checks.append(
            {
                "criterion": "Mandatory Technical Skills",
                "requirement": "None specified",
                "candidate_value": f"{len(cand_set)} skills",
                "outcome": "NOT_REQUIRED",
                "reason": "No mandatory skills specified for this role.",
            }
        )
    elif not cand_set or (len(cand_set) == 1 and not has_skills_heading):
        msg = "Structured skills section could not be reliably extracted from resume; inspect document manually."
        review_reasons.append(msg)
        checks.append(
            {
                "criterion": "Mandatory Technical Skills",
                "requirement": f"{len(required_set)} skills",
                "candidate_value": ", ".join(sorted(cand_set)) or "None Extracted",
                "outcome": "MANUAL_REVIEW",
                "reason": msg,
            }
        )
    else:
        missing_mandatory = sorted(required_set - cand_set)
        if not missing_mandatory:
            checks.append(
                {
                    "criterion": "Mandatory Technical Skills",
                    "requirement": ", ".join(sorted(required_set)[:6]),
                    "candidate_value": f"All {len(required_set)} matched",
                    "outcome": "PASS",
                    "reason": "All mandatory skills found in candidate resume.",
                }
            )
        else:
            msg = f"Missing {len(missing_mandatory)} mandatory skill(s): {', '.join(missing_mandatory[:6])}{'...' if len(missing_mandatory) > 6 else ''}."
            fail_reasons.append(msg)
            checks.append(
                {
                    "criterion": "Mandatory Technical Skills",
                    "requirement": f"{len(required_set)} skills",
                    "candidate_value": f"{len(required_set) - len(missing_mandatory)}/{len(required_set)} matched",
                    "outcome": "FAIL",
                    "reason": msg,
                }
            )

    # 4. Required Certifications Check (when specified)
    req_certs = [c.strip() for c in getattr(jd, "required_certifications", []) if c.strip()]
    if not req_certs:
        checks.append(
            {
                "criterion": "Required Certifications",
                "requirement": "None required",
                "candidate_value": ", ".join(resume.certifications[:3]) or "None listed",
                "outcome": "NOT_REQUIRED",
                "reason": "Job does not mandate specific certifications.",
            }
        )
    else:
        matched_certs = [c for c in req_certs if _match_certification(c, resume.certifications, resume.raw_text)]
        missing_certs = [c for c in req_certs if c not in matched_certs]
        if not missing_certs:
            checks.append(
                {
                    "criterion": "Required Certifications",
                    "requirement": ", ".join(req_certs),
                    "candidate_value": ", ".join(matched_certs),
                    "outcome": "PASS",
                    "reason": "All required certifications verified.",
                }
            )
        elif not resume.certifications:
            msg = f"No certifications section extracted to confirm required credential(s): {', '.join(missing_certs)}."
            review_reasons.append(msg)
            checks.append(
                {
                    "criterion": "Required Certifications",
                    "requirement": ", ".join(req_certs),
                    "candidate_value": "Not Extracted",
                    "outcome": "MANUAL_REVIEW",
                    "reason": msg,
                }
            )
        else:
            msg = f"Missing required certification(s): {', '.join(missing_certs)}."
            fail_reasons.append(msg)
            checks.append(
                {
                    "criterion": "Required Certifications",
                    "requirement": ", ".join(req_certs),
                    "candidate_value": ", ".join(resume.certifications[:3]),
                    "outcome": "FAIL",
                    "reason": msg,
                }
            )

    if fail_reasons:
        overall = NOT_ELIGIBLE
        reasons = fail_reasons + review_reasons
    elif review_reasons:
        overall = NEEDS_MANUAL_REVIEW
        reasons = review_reasons
    else:
        overall = ELIGIBLE
        reasons = ["Meets all mandatory education, experience, skill, and certification requirements."]

    return {
        "eligibility_status": overall,
        "reasons": reasons,
        "checks": checks,
    }


def build_skill_gap_detail(resume: ParsedResume, jd: JobDescription) -> dict[str, Any]:
    """Build detailed mandatory vs preferred skill gap analysis and actionable profile tips."""
    req_set = {normalize_skill(s) for s in jd.required_skills if s.strip()}
    pref_set = {normalize_skill(s) for s in getattr(jd, "preferred_skills", []) if s.strip()} - req_set
    cand_set = {normalize_skill(s) for s in resume.skills if s.strip()}

    matched_mandatory = sorted(req_set & cand_set)
    matched_preferred = sorted(pref_set & cand_set)
    matched_all = sorted((req_set | pref_set) & cand_set)
    missing_mandatory = sorted(req_set - cand_set)
    missing_preferred = sorted(pref_set - cand_set)
    additional_skills = sorted(cand_set - req_set - pref_set)

    suggestions: list[str] = []
    if missing_mandatory:
        suggestions.append(
            f"Prioritize hands-on projects or coursework demonstrating mandatory skills: {', '.join(missing_mandatory[:5])}."
        )
    if missing_preferred:
        suggestions.append(
            f"Gain familiarity with preferred skills ({', '.join(missing_preferred[:4])}) to strengthen competitiveness."
        )
    req_certs = [c for c in getattr(jd, "required_certifications", []) if c.strip()]
    missing_certs = [c for c in req_certs if not _match_certification(c, resume.certifications, resume.raw_text)]
    if missing_certs:
        suggestions.append(
            f"Consider earning or clearly listing required certification(s): {', '.join(missing_certs)}."
        )
    if jd.min_experience_years > 0 and resume.experience_years < jd.min_experience_years:
        suggestions.append(
            f"Highlight internships, freelance engagements, or production projects to bridge the {jd.min_experience_years - resume.experience_years:.1f}-year experience gap."
        )
    if not resume.projects:
        suggestions.append("Add a dedicated Projects section detailing tools used and measurable outcomes.")
    if not suggestions:
        suggestions.append("Strong alignment across required skills; emphasize quantified project impact for interviews.")

    return {
        "matched_skills": matched_all,
        "matched_mandatory_skills": matched_mandatory,
        "matched_preferred_skills": matched_preferred,
        "missing_mandatory_skills": missing_mandatory,
        "missing_preferred_skills": missing_preferred,
        "additional_skills": additional_skills,
        "suggestions": suggestions,
    }


def job_record_to_jd(job_record: dict) -> JobDescription:
    """Convert stored job DB dict into a JobDescription instance."""
    parsed = job_record.get("parsed_jd") or {}
    return JobDescription(
        job_title=job_record.get("job_title") or parsed.get("job_title") or "Target Role",
        raw_text=job_record.get("raw_text") or parsed.get("raw_text") or "",
        required_skills=list(
            job_record.get("required_skills")
            or job_record.get("custom_skills")
            or parsed.get("required_skills")
            or []
        ),
        qualifications=list(parsed.get("qualifications") or []),
        min_experience_years=float(
            job_record.get("min_experience_years")
            if job_record.get("min_experience_years") is not None
            else parsed.get("min_experience_years", 0.0)
        ),
        important_keywords=list(parsed.get("important_keywords") or []),
        company_name=job_record.get("company_name") or parsed.get("company_name") or "",
        preferred_skills=list(job_record.get("preferred_skills") or parsed.get("preferred_skills") or []),
        min_education=job_record.get("min_education") or parsed.get("min_education") or "Any",
        required_certifications=list(
            job_record.get("required_certifications") or parsed.get("required_certifications") or []
        ),
        job_location=job_record.get("job_location") or parsed.get("job_location") or "",
        employment_type=job_record.get("employment_type") or parsed.get("employment_type") or "Full-time",
        salary_range=job_record.get("salary_range") or parsed.get("salary_range") or "",
    )


def recommend_best_fit_jobs(
    resume: ParsedResume,
    job_records: list[dict],
    preprocessor: TextPreprocessor | None = None,
    top_n: int = 5,
) -> list[dict[str, Any]]:
    """Recommend top-N best-fit jobs for a candidate across all stored jobs using TF-IDF & structured alignment."""
    if not job_records:
        return []

    prep = preprocessor or TextPreprocessor()
    res_proc = prep.preprocess(resume.raw_text).processed_text or resume.raw_text.lower()
    jds = [job_record_to_jd(jr) for jr in job_records]
    jd_procs = [prep.preprocess(jd.raw_text).processed_text or jd.raw_text.lower() for jd in jds]

    docs = [res_proc] + jd_procs
    vectorizer = TfidfVectorizer(stop_words="english", max_features=1500, ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform(docs)
    sim_scores = cosine_similarity(matrix[0:1], matrix[1:]).flatten()

    proj_text = " ".join(resume.projects).lower()
    recommendations: list[dict[str, Any]] = []

    for idx, (jr, jd) in enumerate(zip(job_records, jds)):
        sim_pct = round(float(np.clip(sim_scores[idx], 0.0, 1.0)) * 100.0, 2)
        req_set = {normalize_skill(s) for s in jd.required_skills if s.strip()}
        pref_set = {normalize_skill(s) for s in jd.preferred_skills if s.strip()} - req_set
        cand_set = {normalize_skill(s) for s in resume.skills if s.strip()}

        matched = sorted((req_set | pref_set) & cand_set)
        missing = sorted(req_set - cand_set)
        skill_pct = round((len(req_set & cand_set) / len(req_set)) * 100.0, 2) if req_set else (100.0 if cand_set else 0.0)

        breakdown = compute_job_match_breakdown(resume, jd, sim_pct, skill_pct)
        # Small project keyword bonus inside explanation
        proj_hits = [s for s in req_set if s in proj_text]
        eligibility = check_candidate_eligibility(resume, jd)

        exp_summary_text = (
            f"Experience ({resume.experience_years:.1f} yrs vs {jd.min_experience_years:.1f} yrs min)"
            if jd.min_experience_years > 0
            else f"{resume.experience_years:.1f} yrs experience"
        )
        explanation_parts = [
            f"TF-IDF textual alignment of {sim_pct:.1f}%",
            f"matches {len(req_set & cand_set)}/{len(req_set)} mandatory skills" if req_set else f"{len(cand_set)} skills detected",
            exp_summary_text,
        ]
        if proj_hits:
            explanation_parts.append(f"relevant projects using {', '.join(sorted(proj_hits)[:3])}")
        if resume.certifications:
            explanation_parts.append(f"{len(resume.certifications)} certification(s) on file")

        recommendations.append(
            {
                "job_id": jr.get("id"),
                "job_title": jd.job_title,
                "company_name": jd.company_name or "Company Not Specified",
                "job_location": jd.job_location or "Not Specified",
                "employment_type": jd.employment_type or "Full-time",
                "matching_percentage": breakdown["job_match_score_pct"],
                "similarity_score_pct": sim_pct,
                "skill_match_pct": skill_pct,
                "matched_skills": matched,
                "missing_skills": missing,
                "missing_preferred_skills": sorted(pref_set - cand_set),
                "eligibility_status": eligibility["eligibility_status"],
                "eligibility_reasons": eligibility["reasons"],
                "explanation": "; ".join(explanation_parts) + ".",
            }
        )

    recommendations.sort(
        key=lambda item: (
            -item["matching_percentage"],
            0 if item["eligibility_status"] == ELIGIBLE else (1 if item["eligibility_status"] == NEEDS_MANUAL_REVIEW else 2),
            -item["similarity_score_pct"],
        )
    )
    for rank_idx, rec in enumerate(recommendations[:top_n], start=1):
        rec["rank"] = rank_idx
    return recommendations[:top_n]
