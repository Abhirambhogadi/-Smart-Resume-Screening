"""Tests for Advanced Recruitment Modules 1-7: Scoring, Multi-Job CRUD, Eligibility, Recommendations, Reports & Settings."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app
from src.jd_manager import parse_job_description
from src.parser import parse_resume_bytes
from src.recruitment import (
    ELIGIBLE,
    NEEDS_MANUAL_REVIEW,
    NOT_ELIGIBLE,
    build_skill_gap_detail,
    check_candidate_eligibility,
    compute_job_match_breakdown,
    evaluate_resume_quality,
    recommend_best_fit_jobs,
)


def test_certifications_quality_eligibility_and_skill_gap_units() -> None:
    jd = parse_job_description(
        raw_text=(
            "We need a Backend ML Engineer with B.Tech in Computer Science, 2 years experience, "
            "strong Python, FastAPI, Scikit-learn, SQL, and Docker preferred."
        ),
        job_title="Backend ML Engineer",
        company_name="TechNova",
        custom_required_skills=["python", "fastapi", "scikit-learn", "sql"],
        preferred_skills=["docker", "kubernetes"],
        min_education="Bachelor's",
        min_experience_override=2.0,
        required_certifications=["AWS Certified"],
        job_location="Hyderabad",
        employment_type="Full-time",
        salary_range="10-15 LPA",
    )

    eligible_resume = parse_resume_bytes(
        "eligible_cand.txt",
        b"""Kavya Nair
Email: kavya@example.com | Phone: +91 98765 44321
EDUCATION
B.Tech in Computer Science, IIIT Hyderabad (2019 - 2023)
SKILLS
Python, FastAPI, Scikit-learn, SQL, Docker, Git
EXPERIENCE
3 years as Backend ML Engineer deploying APIs and NLP pipelines (improved latency by 35%).
CERTIFICATIONS
AWS Certified Solutions Architect
PROJECTS
Smart Recruitment API: Built production FastAPI and ML scoring service.
""",
    )
    assert any("AWS Certified" in c for c in eligible_resume.certifications)

    qual = evaluate_resume_quality(eligible_resume)
    assert 75 <= qual["quality_score_pct"] <= 100
    assert qual["quality_grade"] in {"Strong", "Excellent"}

    elig = check_candidate_eligibility(eligible_resume, jd)
    assert elig["eligibility_status"] == ELIGIBLE

    gap = build_skill_gap_detail(eligible_resume, jd)
    assert set(["python", "fastapi", "scikit-learn", "sql"]).issubset(set(gap["matched_mandatory_skills"]))
    assert gap["missing_mandatory_skills"] == []
    assert "kubernetes" in gap["missing_preferred_skills"]
    assert "git" in gap["additional_skills"]

    # Missing education / experience / certs must trigger NEEDS MANUAL REVIEW (never auto-reject)
    sparse_resume = parse_resume_bytes(
        "sparse_cand.txt",
        b"""Arjun Das
Email: arjun@example.com
Profile
Passionate technologist who builds Python automation scripts.
""",
    )
    elig_sparse = check_candidate_eligibility(sparse_resume, jd)
    assert elig_sparse["eligibility_status"] == NEEDS_MANUAL_REVIEW

    # Explicitly insufficient experience + wrong degree tier + missing mandatory skills -> NOT ELIGIBLE
    under_qual_resume = parse_resume_bytes(
        "junior_cand.txt",
        b"""Neha Kapoor
Email: neha@example.com
EDUCATION
Diploma in Web Design
SKILLS
HTML, CSS, Figma
EXPERIENCE
0.5 years frontend intern
CERTIFICATIONS
Meta Frontend Developer Certificate
""",
    )
    elig_under = check_candidate_eligibility(under_qual_resume, jd)
    assert elig_under["eligibility_status"] == NOT_ELIGIBLE

    # Separate match score vs quality evaluation is deterministic
    m1 = compute_job_match_breakdown(eligible_resume, jd, 82.0, 100.0)
    m2 = compute_job_match_breakdown(eligible_resume, jd, 82.0, 100.0)
    assert m1["job_match_score_pct"] == m2["job_match_score_pct"]
    assert m1["job_match_score_pct"] != qual["quality_score_pct"]


def test_top5_job_recommendations_unit() -> None:
    resume = parse_resume_bytes(
        "ml_cand.txt",
        b"""Siddharth Menon
B.Tech Computer Science
Skills: Python, Scikit-learn, NLTK, TF-IDF, FastAPI, SQL
Experience: 2.5 years ML Engineering
Projects: NLP Resume Screener using TF-IDF and Cosine Similarity
Certifications: TensorFlow Developer Certificate
""",
    )
    jobs = [
        {
            "id": i,
            "job_title": title,
            "company_name": f"Co {i}",
            "raw_text": desc,
            "required_skills": req,
            "preferred_skills": ["docker"],
            "min_education": "Bachelor's",
            "min_experience_years": 1.0,
            "required_certifications": [],
            "job_location": "Remote",
            "employment_type": "Full-time",
        }
        for i, (title, desc, req) in enumerate(
            [
                ("NLP & ML Engineer", "Seeking NLP & ML Engineer with Python, TF-IDF, NLTK, Scikit-learn, FastAPI.", ["python", "nlp", "tf-idf", "scikit-learn", "fastapi"]),
                ("Python Backend Developer", "Backend Engineer using Python, FastAPI, SQL, REST APIs.", ["python", "fastapi", "sql"]),
                ("Data Analyst", "BI Analyst skilled in SQL, Excel, Tableau, Power BI.", ["sql", "excel", "tableau"]),
                ("Frontend React Developer", "React, TypeScript, CSS, HTML frontend UI engineer.", ["react", "typescript", "css"]),
                ("Cloud DevOps Engineer", "AWS, Kubernetes, Docker, Jenkins CI/CD engineer.", ["aws", "kubernetes", "docker"]),
                ("iOS Mobile Engineer", "Swift, iOS UIKit & SwiftUI developer.", ["swift"]),
            ],
            start=1,
        )
    ]
    recs = recommend_best_fit_jobs(resume, jobs, top_n=5)
    assert len(recs) == 5
    assert recs[0]["job_title"] == "NLP & ML Engineer"
    assert recs[0]["eligibility_status"] == ELIGIBLE
    assert recs[0]["matching_percentage"] >= recs[1]["matching_percentage"]


def test_full_platform_api_workflow(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "platform.db")
    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Platform Lead",
                "username": "platform_lead",
                "email": "lead@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 200
        hdr = {"Authorization": f"Bearer {reg.json()['token']}"}

        # Duplicate upload detection + parsing certifications
        r_bytes = (
            b"Meera Sundaram\nEmail: meera.s@example.com\nPhone: +91 99887 76655\n"
            b"EDUCATION\nM.Tech in Data Science\n"
            b"SKILLS\nPython, Scikit-learn, NLP, TF-IDF, FastAPI, SQL, Docker\n"
            b"EXPERIENCE\n3 years Machine Learning Engineer\n"
            b"CERTIFICATIONS\nAWS Certified Developer\n"
            b"PROJECTS\nSmart Resume Matcher using TF-IDF & Logistic Regression"
        )
        up1 = client.post(
            "/api/resumes/upload",
            headers=hdr,
            files=[("files", ("meera.txt", r_bytes, "text/plain"))],
        )
        assert up1.status_code == 200
        assert up1.json()["duplicates"] == []
        assert len(up1.json()["uploaded"][0]["certifications"]) >= 1

        up_dup = client.post(
            "/api/resumes/upload",
            headers=hdr,
            files=[("files", ("meera.txt", r_bytes, "text/plain"))],
        )
        assert up_dup.status_code == 200
        assert "meera.txt" in up_dup.json()["duplicates"]
        assert up_dup.json()["total_resumes"] == 1

        # Load sample resumes too for clustering/ranking coverage
        assert client.post("/api/resumes/load-samples", headers=hdr).status_code == 200

        # Module 3: List seeded jobs, then create, update, select, delete job requirements
        seeded_jobs = client.get("/api/jobs", headers=hdr)
        assert seeded_jobs.status_code == 200
        assert len(seeded_jobs.json()["jobs"]) >= 3

        create_job = client.post(
            "/api/jobs",
            headers=hdr,
            json={
                "job_title": "Lead NLP Architect",
                "company_name": "VisionAI Corp",
                "raw_text": "Seeking Lead NLP Architect with Python, NLP, TF-IDF, Scikit-learn, FastAPI. 2 years minimum experience.",
                "required_skills": ["python", "nlp", "tf-idf", "scikit-learn", "fastapi"],
                "preferred_skills": ["docker", "aws"],
                "min_education": "Bachelor's",
                "min_experience_years": 2.0,
                "required_certifications": ["AWS Certified"],
                "job_location": "Remote",
                "employment_type": "Full-time",
                "salary_range": "18-24 LPA",
                "set_active": True,
            },
        )
        assert create_job.status_code == 200
        new_job_id = create_job.json()["job"]["id"]

        upd_job = client.put(
            f"/api/jobs/{new_job_id}",
            headers=hdr,
            json={
                "job_title": "Senior NLP Engineer",
                "company_name": "VisionAI Corp",
                "raw_text": "Seeking Senior NLP Engineer with Python, NLP, TF-IDF, Scikit-learn, FastAPI. 2 years minimum experience.",
                "required_skills": ["python", "nlp", "tf-idf", "scikit-learn"],
                "preferred_skills": ["docker"],
                "min_education": "Bachelor's",
                "min_experience_years": 2.0,
                "required_certifications": [],
                "job_location": "Bengaluru / Remote",
                "employment_type": "Full-time",
                "salary_range": "16-22 LPA",
                "set_active": True,
            },
        )
        assert upd_job.status_code == 200
        assert upd_job.json()["job"]["job_title"] == "Senior NLP Engineer"

        # Module 2: Score endpoint
        score_resp = client.post("/api/score", headers=hdr, json={"job_id": new_job_id})
        assert score_resp.status_code == 200
        assert len(score_resp.json()["scores"]) >= 9
        first_score = score_resp.json()["scores"][0]
        assert 0 <= first_score["job_match_score"]["job_match_score_pct"] <= 100
        assert 0 <= first_score["resume_quality"]["quality_score_pct"] <= 100

        # Module 4: Eligibility endpoint
        elig_resp = client.post("/api/eligibility/check", headers=hdr, json={"job_id": new_job_id})
        assert elig_resp.status_code == 200
        statuses = {e["eligibility_status"] for e in elig_resp.json()["evaluations"]}
        assert statuses.issubset({ELIGIBLE, NOT_ELIGIBLE, NEEDS_MANUAL_REVIEW})

        # Module 5: Recommendations endpoint
        rec_resp = client.post("/api/recommendations", headers=hdr, json={"top_n": 5})
        assert rec_resp.status_code == 200
        assert 1 <= len(rec_resp.json()["recommendations"]) <= 5

        # Module 7: Screening + Quick Review Actions (Shortlist / Review / Reject)
        scr = client.post("/api/screening/run", headers=hdr, json={"n_clusters": 3})
        assert scr.status_code == 200
        ranked = scr.json()["bundle"]["ranked_matches"]
        top_id = ranked[0]["resume_id"]
        assert client.put(
            f"/api/candidates/{top_id}/review",
            headers=hdr,
            json={"status": "shortlist", "notes": "Top score and eligible"},
        ).json()["status"] == "Shortlisted (Human Verified)"

        # Reports, Dashboard 6 KPIs, Eligibility Chart, Settings
        dash = client.get("/api/dashboard", headers=hdr).json()
        for key in (
            "total_resumes",
            "total_jobs",
            "eligible_count",
            "not_eligible_count",
            "manual_review_count",
            "shortlisted_count",
        ):
            assert key in dash
        assert dash["shortlisted_count"] == 1

        rep = client.get("/api/reports", headers=hdr)
        assert rep.status_code == 200
        assert rep.json()["summary"]["total_jobs"] >= 3

        echart = client.get("/api/charts/eligibility", headers=hdr)
        assert echart.status_code == 200
        assert echart.content.startswith(b"\x89PNG")

        upd_set = client.put("/api/settings", headers=hdr, json={"mask_pii": False, "default_clusters": 4})
        assert upd_set.status_code == 200
        assert upd_set.json()["preferences"]["default_clusters"] == 4
        assert upd_set.json()["preferences"]["mask_pii"] is False

        # Delete custom job cleanly
        del_resp = client.delete(f"/api/jobs/{new_job_id}", headers=hdr)
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True
