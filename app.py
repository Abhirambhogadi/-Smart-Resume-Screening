"""Main Streamlit Application: Smart Resume Screening System Using NLP and Machine Learning."""

from __future__ import annotations

import streamlit as st

from src.config import JOB_DESCRIPTIONS_DIR, SAMPLE_RESUMES_DIR
from src.jd_manager import parse_job_description
from src.parser import ResumeParseError, parse_resume_file
from src.pipeline import run_screening_pipeline
from src.storage import ensure_runtime_dirs, save_screening_snapshot
from ui.pages.about_project import render_about_project
from ui.pages.candidate_profile import render_candidate_profile
from ui.pages.candidate_ranking import render_candidate_ranking
from ui.pages.home_dashboard import render_home_dashboard
from ui.pages.job_description import render_job_description_page
from ui.pages.resume_analysis import render_resume_analysis
from ui.pages.resume_classification import render_resume_classification
from ui.pages.resume_clustering import render_resume_clustering
from ui.pages.skill_gap_analysis import render_skill_gap_analysis
from ui.pages.upload_resumes import render_upload_resumes
from ui.styles import apply_custom_theme

PAGES = [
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


def _init_session_state() -> None:
    ensure_runtime_dirs()
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "Home / Dashboard"
    if "resumes" not in st.session_state:
        st.session_state["resumes"] = []
    if "mask_pii" not in st.session_state:
        st.session_state["mask_pii"] = True
    if "prefer_spacy" not in st.session_state:
        st.session_state["prefer_spacy"] = False
    if "review_overrides" not in st.session_state:
        st.session_state["review_overrides"] = {}
    if "jd_text" not in st.session_state:
        default_jd_path = JOB_DESCRIPTIONS_DIR / "ml_engineer_jd.txt"
        if default_jd_path.exists():
            raw = default_jd_path.read_text(encoding="utf-8")
            parsed = parse_job_description(raw)
            st.session_state["jd_text"] = parsed.raw_text
            st.session_state["jd_title"] = parsed.job_title
            st.session_state["jd_custom_skills"] = ", ".join(parsed.required_skills)
            st.session_state["jd_min_exp"] = parsed.min_experience_years
            st.session_state["parsed_jd"] = parsed
        else:
            st.session_state["jd_text"] = ""
            st.session_state["jd_title"] = "Junior AI / ML Engineer"
            st.session_state["jd_custom_skills"] = ""
            st.session_state["jd_min_exp"] = 1.0


def execute_screening_pipeline() -> None:
    """Run the 5-layer NLP + ML screening pipeline with progress feedback."""
    resumes = st.session_state.get("resumes", [])
    jd_text = st.session_state.get("jd_text", "")
    if not resumes:
        st.warning("Please upload or load resumes before running the screening pipeline.")
        return
    if not jd_text.strip():
        st.warning("Please provide a job description before running the screening pipeline.")
        return

    progress_bar = st.progress(0, text="Starting Smart Resume Screening pipeline...")
    try:
        custom_skills_raw = st.session_state.get("jd_custom_skills", "")
        custom_skills = [s.strip() for s in custom_skills_raw.split(",") if s.strip()]
        bundle = run_screening_pipeline(
            resumes=resumes,
            jd_text=jd_text,
            jd_title=st.session_state.get("jd_title", ""),
            custom_required_skills=custom_skills or None,
            min_experience_override=st.session_state.get("jd_min_exp"),
            n_clusters=3,
            prefer_spacy=st.session_state.get("prefer_spacy", False),
            existing_overrides=st.session_state.get("review_overrides", {}),
            classifier=st.session_state.get("classifier_obj"),
            progress_callback=lambda pct, msg: progress_bar.progress(pct, text=msg),
        )
        st.session_state["screening_bundle"] = bundle
        st.session_state["parsed_jd"] = bundle.job_description
        st.session_state["classifier_eval"] = bundle.classification_evaluation
        save_screening_snapshot(
            job_title=bundle.job_description.job_title,
            ranked_results=[m.to_dict() for m in bundle.ranked_matches],
            classification_eval=bundle.classification_evaluation.to_dict(),
        )
        st.success(
            f"Successfully screened {len(bundle.ranked_matches)} candidate(s) against '{bundle.job_description.job_title}'."
        )
    except Exception as exc:
        st.error(f"Screening pipeline error: {exc}")
    finally:
        progress_bar.empty()


def _load_samples_and_screen() -> None:
    sample_files = sorted(SAMPLE_RESUMES_DIR.glob("*"))
    parsed_list = []
    for path in sample_files:
        if path.suffix.lower() in {".pdf", ".docx", ".txt"}:
            try:
                parsed_list.append(parse_resume_file(path))
            except ResumeParseError:
                continue
    st.session_state["resumes"] = parsed_list
    if parsed_list:
        execute_screening_pipeline()


def main() -> None:
    st.set_page_config(
        page_title="Smart Resume Screening System",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    apply_custom_theme()
    _init_session_state()

    if st.session_state.pop("trigger_sample_and_screen", False):
        _load_samples_and_screen()

    with st.sidebar:
        st.markdown("## Smart Resume Screening")
        st.caption("NLP & Machine Learning Suite")
        st.markdown("---")

        selected_page = st.radio(
            "Navigation",
            options=PAGES,
            index=PAGES.index(st.session_state["current_page"]),
            key="nav_radio",
        )
        st.session_state["current_page"] = selected_page

        st.markdown("---")
        resumes_count = len(st.session_state.get("resumes", []))
        st.caption(f"Resumes Loaded: **{resumes_count}**")
        st.caption(f"Target Role: **{st.session_state.get('jd_title', 'Not Set')}**")

        if st.button("Run / Refresh Screening", type="primary", use_container_width=True):
            execute_screening_pipeline()

    page = st.session_state["current_page"]
    if page == "Home / Dashboard":
        render_home_dashboard()
    elif page == "Upload Resumes":
        render_upload_resumes(execute_screening_pipeline)
    elif page == "Job Description":
        render_job_description_page(execute_screening_pipeline)
    elif page == "Resume Analysis":
        render_resume_analysis()
    elif page == "Candidate Ranking":
        render_candidate_ranking()
    elif page == "Skill Gap Analysis":
        render_skill_gap_analysis()
    elif page == "Resume Classification":
        render_resume_classification()
    elif page == "Resume Clustering":
        render_resume_clustering()
    elif page == "Candidate Profile":
        render_candidate_profile()
    elif page == "About Project":
        render_about_project()


if __name__ == "__main__":
    main()
