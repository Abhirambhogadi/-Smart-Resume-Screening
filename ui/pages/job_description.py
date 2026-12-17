"""Page 3: Job Description Management (Module 2)."""

from __future__ import annotations

import streamlit as st

from src.config import JOB_DESCRIPTIONS_DIR
from src.jd_manager import parse_job_description
from ui.components import render_page_header, render_skill_pills


def render_job_description_page(run_pipeline_fn) -> None:
    render_page_header(
        "Job Description Management",
        "Create, load, or customize the target job description, required skills, qualifications, and experience threshold.",
    )

    preset_files = sorted(JOB_DESCRIPTIONS_DIR.glob("*.txt"))
    preset_map = {p.stem.replace("_", " ").title(): p for p in preset_files}

    col_editor, col_analysis = st.columns([1.45, 1.05])
    with col_editor:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Job Description Editor")

        preset_choice = st.selectbox(
            "Load Sample Job Description Template",
            ["Custom / Keep Current"] + list(preset_map.keys()),
        )
        if st.button("Apply Selected Template", disabled=(preset_choice == "Custom / Keep Current")):
            content = preset_map[preset_choice].read_text(encoding="utf-8")
            st.session_state["jd_text"] = content
            parsed_preview = parse_job_description(content)
            st.session_state["jd_title"] = parsed_preview.job_title
            st.session_state["jd_custom_skills"] = ", ".join(parsed_preview.required_skills)
            st.session_state["jd_min_exp"] = parsed_preview.min_experience_years
            st.success(f"Loaded template: {preset_choice}")

        jd_title = st.text_input(
            "Job Title",
            value=st.session_state.get("jd_title", "Junior AI / ML & NLP Engineer"),
        )
        jd_text = st.text_area(
            "Job Description Text",
            value=st.session_state.get("jd_text", ""),
            height=260,
            placeholder="Paste full job description including responsibilities, required skills, qualifications, and experience...",
        )
        custom_skills_str = st.text_input(
            "Required Skills (comma-separated, merged with auto-extracted skills)",
            value=st.session_state.get("jd_custom_skills", ""),
            placeholder="e.g., python, scikit-learn, nlp, tf-idf, streamlit",
        )
        min_exp = st.number_input(
            "Minimum Required Experience (Years)",
            min_value=0.0,
            max_value=25.0,
            step=0.5,
            value=float(st.session_state.get("jd_min_exp", 1.0)),
        )

        b1, b2 = st.columns(2)
        with b1:
            save_jd_btn = st.button("Save & Analyze JD", type="primary", use_container_width=True)
        with b2:
            run_btn = st.button(
                "Save JD & Run Screening",
                use_container_width=True,
                disabled=not bool(st.session_state.get("resumes")),
            )
        st.markdown("</div>", unsafe_allow_html=True)

    if save_jd_btn or run_btn:
        try:
            custom_skills = [s.strip() for s in custom_skills_str.split(",") if s.strip()]
            jd_obj = parse_job_description(
                raw_text=jd_text,
                job_title=jd_title,
                custom_required_skills=custom_skills or None,
                min_experience_override=min_exp,
            )
            st.session_state["jd_title"] = jd_obj.job_title
            st.session_state["jd_text"] = jd_obj.raw_text
            st.session_state["jd_custom_skills"] = ", ".join(jd_obj.required_skills)
            st.session_state["jd_min_exp"] = jd_obj.min_experience_years
            st.session_state["parsed_jd"] = jd_obj
            st.success("Job description validated and analyzed.")
            if run_btn:
                run_pipeline_fn()
        except ValueError as exc:
            st.error(str(exc))

    with col_analysis:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Extracted Job Requirements")
        parsed_jd = st.session_state.get("parsed_jd")
        if parsed_jd is None and st.session_state.get("jd_text", "").strip():
            try:
                parsed_jd = parse_job_description(st.session_state["jd_text"])
                st.session_state["parsed_jd"] = parsed_jd
            except ValueError:
                parsed_jd = None

        if parsed_jd:
            st.write(f"**Role:** {parsed_jd.job_title}")
            st.write(f"**Experience Requirement:** {parsed_jd.min_experience_years:.1f} years")
            st.write(f"**Extracted Required Skills ({len(parsed_jd.required_skills)}):**")
            render_skill_pills(parsed_jd.required_skills, variant="neutral", empty_text="No known skills detected.")
            st.write("**Detected Qualifications:**")
            if parsed_jd.qualifications:
                for q in parsed_jd.qualifications:
                    st.caption(f"• {q}")
            else:
                st.caption("No explicit degree line parsed.")
            st.write("**Top Important NLP Keywords:**")
            render_skill_pills(parsed_jd.important_keywords, variant="neutral")
        else:
            st.info("Enter a job description and click **Save & Analyze JD**.")
        st.markdown("</div>", unsafe_allow_html=True)
