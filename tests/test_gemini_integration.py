
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.gemini_service import GeminiServiceError


MOCK_ANALYSIS = {
    "provider": "Google Gemini",
    "model": "gemini-2.5-flash",
    "analysis": {
        "overall_summary": "Good alignment with the AI/ML Engineer role.",
        "matched_skills": ["Python", "Scikit-learn"],
        "missing_skills": ["Docker"],
        "experience_analysis": "Relevant technical experience.",
        "education_analysis": "Relevant computer science education.",
        "project_strengths": ["Machine learning project"],
        "resume_improvements": ["Add measurable project outcomes."],
        "interview_questions": ["Explain your ML project."],
        "limitations": ["Some experience details need verification."],
    },
    "notice": "AI-generated assistance only. Human review is required.",
}


def prepare_candidate(client):
    demo = client.post("/api/auth/demo")
    assert demo.status_code == 200

    upload = client.post(
        "/api/resumes/upload",
        files=[
            (
                "files",
                (
                    "gemini_test_candidate.txt",
                    b"Test Candidate\n"
                    b"Email: candidate@example.com\n"
                    b"Education: B.Tech Computer Science\n"
                    b"Skills: Python, Scikit-learn, Machine Learning\n"
                    b"Experience: 2 years ML Engineer\n",
                    "text/plain",
                ),
            )
        ],
    )
    assert upload.status_code == 200

    resume_id = upload.json()["uploaded"][0]["resume_id"]

    jd = client.put(
        "/api/jd",
        json={
            "job_title": "AI / ML Engineer",
            "raw_text": (
                "Seeking Python, Scikit-learn and Machine Learning "
                "experience. Docker is preferred."
            ),
            "custom_required_skills": ["python", "scikit-learn"],
            "min_experience_years": 1,
        },
    )
    assert jd.status_code == 200

    screening = client.post(
        "/api/screening/run",
        json={"n_clusters": 2, "prefer_spacy": False},
    )
    assert screening.status_code == 200

    return resume_id


def test_gemini_requires_explicit_confirmation(tmp_path: Path):
    app = create_app(db_path=tmp_path / "gemini_consent.db")

    with TestClient(app) as client:
        resume_id = prepare_candidate(client)

        response = client.post(
            f"/api/candidates/{resume_id}/ai-analysis",
            json={"confirm_external_processing": False},
        )

        assert response.status_code == 400
        assert "confirmation" in response.json()["detail"].lower()


def test_gemini_analysis_success_does_not_change_screening(
    tmp_path: Path, monkeypatch
):
    import backend.app as app_module

    app = create_app(db_path=tmp_path / "gemini_success.db")

    monkeypatch.setattr(
        app_module,
        "analyze_resume_with_gemini",
        lambda resume, job: MOCK_ANALYSIS,
    )

    with TestClient(app) as client:
        resume_id = prepare_candidate(client)

        review = client.put(
            f"/api/candidates/{resume_id}/review",
            json={
                "status": "Shortlisted (Human Verified)",
                "notes": "Human review test",
            },
        )
        assert review.status_code == 200

        before = client.get("/api/screening/latest").json()["bundle"]
        before_candidate = next(
            item for item in before["ranked_matches"]
            if item["resume_id"] == resume_id
        )

        response = client.post(
            f"/api/candidates/{resume_id}/ai-analysis",
            json={"confirm_external_processing": True},
        )

        assert response.status_code == 200
        assert response.json()["analysis"] == MOCK_ANALYSIS
        assert response.json()["screening_scores_changed"] is False
        assert response.json()["human_decision_changed"] is False

        after = client.get("/api/screening/latest").json()["bundle"]
        after_candidate = next(
            item for item in after["ranked_matches"]
            if item["resume_id"] == resume_id
        )

        assert (
            after_candidate["job_match_score_pct"]
            == before_candidate["job_match_score_pct"]
        )
        assert (
            after_candidate["human_review_status"]
            == before_candidate["human_review_status"]
        )


def test_gemini_service_failure_returns_503(tmp_path: Path, monkeypatch):
    import backend.app as app_module

    def fail_analysis(resume, job):
        raise GeminiServiceError("Gemini analysis is temporarily unavailable.")

    monkeypatch.setattr(
        app_module,
        "analyze_resume_with_gemini",
        fail_analysis,
    )

    app = create_app(db_path=tmp_path / "gemini_failure.db")

    with TestClient(app) as client:
        resume_id = prepare_candidate(client)

        response = client.post(
            f"/api/candidates/{resume_id}/ai-analysis",
            json={"confirm_external_processing": True},
        )

        assert response.status_code == 503
        assert "temporarily unavailable" in response.json()["detail"]
