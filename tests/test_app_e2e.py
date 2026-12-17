"""End-to-End Integration and Streamlit App Functionality Tests."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.config import JOB_DESCRIPTIONS_DIR, SAMPLE_RESUMES_DIR
from src.parser import parse_resume_file
from src.pipeline import run_screening_pipeline


def test_end_to_end_pipeline_on_sample_data() -> None:
    resumes = [
        parse_resume_file(p)
        for p in sorted(SAMPLE_RESUMES_DIR.glob("*"))
        if p.suffix.lower() in {".pdf", ".docx", ".txt"}
    ]
    jd_text = (JOB_DESCRIPTIONS_DIR / "ml_engineer_jd.txt").read_text(encoding="utf-8")

    bundle = run_screening_pipeline(resumes=resumes, jd_text=jd_text, n_clusters=3)
    assert len(bundle.ranked_matches) == len(resumes)
    # Scores must be strictly non-increasing in ranking order
    scores = [m.similarity_score_pct for m in bundle.ranked_matches]
    assert scores == sorted(scores, reverse=True)
    assert bundle.classification_evaluation.cv_accuracy_mean > 70.0
    assert bundle.clustering.effective_k == 3


def test_streamlit_app_all_pages_render_without_exceptions() -> None:
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception

    # Trigger sample load + screening from Home page button
    load_btn = next(b for b in at.button if "Load Sample Data" in b.label)
    load_btn.click().run()
    assert not at.exception
    assert "screening_bundle" in at.session_state

    # Navigate across all 10 required pages via sidebar radio
    pages = [
        "Home / Dashboard",
        "Upload Resumes",
        "Job Description",
        "Resume Analysis",
        "Candidate Ranking",
        "Skill Gap Analysis",
        "Resume Classification",
        "Resume Clustering",
        "Candidate Profile",
        "About Project",
    ]
    for page in pages:
        at.sidebar.radio(key="nav_radio").set_value(page).run()
        assert not at.exception, f"Exception on page: {page}"


def test_streamlit_clustering_edge_cases_one_two_and_many_resumes() -> None:
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    sample_paths = [
        p
        for p in sorted(SAMPLE_RESUMES_DIR.glob("*"))
        if p.suffix.lower() in {".pdf", ".docx", ".txt"}
    ]
    jd_text = (JOB_DESCRIPTIONS_DIR / "ml_engineer_jd.txt").read_text(encoding="utf-8")

    # Case 1: Fewer than 2 resumes -> warning shown, no slider, no exception
    at1 = AppTest.from_file(str(app_path), default_timeout=30)
    res_one = [parse_resume_file(sample_paths[0])]
    at1.session_state["resumes"] = res_one
    at1.session_state["screening_bundle"] = run_screening_pipeline(res_one, jd_text, n_clusters=2)
    at1.session_state["current_page"] = "Resume Clustering"
    at1.run()
    assert not at1.exception
    assert len(at1.slider) == 0
    assert any("At least 2 resumes are required" in w.value for w in at1.warning)

    # Case 2: Exactly 2 resumes -> K=2 automatically, no slider, no StreamlitInvalidMinMaxError
    at2 = AppTest.from_file(str(app_path), default_timeout=30)
    res_two = [parse_resume_file(p) for p in sample_paths[:2]]
    at2.session_state["resumes"] = res_two
    at2.session_state["screening_bundle"] = run_screening_pipeline(res_two, jd_text, n_clusters=2)
    at2.session_state["current_page"] = "Resume Clustering"
    at2.run()
    assert not at2.exception
    assert len(at2.slider) == 0
    assert any("automatically set to 2" in info.value for info in at2.info)

    # Case 3: More than 2 resumes -> slider rendered with min=2, max=min(10, n_resumes)
    at3 = AppTest.from_file(str(app_path), default_timeout=30)
    res_many = [parse_resume_file(p) for p in sample_paths]
    at3.session_state["resumes"] = res_many
    at3.session_state["screening_bundle"] = run_screening_pipeline(res_many, jd_text, n_clusters=3)
    at3.session_state["current_page"] = "Resume Clustering"
    at3.run()
    assert not at3.exception
    assert len(at3.slider) == 1
    assert at3.slider[0].min == 2
    assert at3.slider[0].max == min(10, len(res_many))
