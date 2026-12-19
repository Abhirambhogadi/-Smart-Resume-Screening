"""Page 9: Candidate Profile & Recruiter Human Review Override (Module 10)."""

from __future__ import annotations

import streamlit as st

from src.config import HUMAN_REVIEW_STATUSES
from src.parser import mask_pii
from src.storage import save_screening_snapshot
from ui.components import render_fairness_notice, render_page_header, render_skill_pills


def render_candidate_profile() -> None:
    render_page_header(
        "Candidate Profile & Recruiter Review",
        "Detailed candidate inspection with education, skills, experience, projects, match scores, and human review override.",
    )

    bundle = st.session_state.get("screening_bundle")
    if not bundle:
        st.info("Run the screening pipeline first to inspect individual candidate profiles.")
        return

    render_fairness_notice()

    ranked = bundle.ranked_matches
    resume_map = {r.resume_id: r for r in bundle.resumes}
    id_list = [r.resume_id for r in ranked]
    label_map = {
        r.resume_id: f"Rank #{r.rank} — {r.candidate_name} ({r.similarity_score_pct:.1f}%)"
        for r in ranked
    }

    default_id = st.session_state.get("selected_candidate_id")
    default_idx = id_list.index(default_id) if default_id in id_list else 0

    selected_id = st.selectbox(
        "Select Candidate",
        options=id_list,
        index=default_idx,
        format_func=lambda rid: label_map[rid],
    )
    st.session_state["selected_candidate_id"] = selected_id

    match = next(m for m in ranked if m.resume_id == selected_id)
    resume = resume_map[selected_id]
    pred = bundle.classifications.get(selected_id)
    cluster_assign = next(
        (a for a in bundle.clustering.assignments if a.resume_id == selected_id), None
    )

    mask_enabled = st.session_state.get("mask_pii", True)
    reveal_contact = st.checkbox(
        "Reveal Full Contact Details for Outreach",
        value=not mask_enabled,
        help="By default PII is masked unless explicitly revealed by the recruiter.",
    )

    # Top KPI Strip
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Rank", f"#{match.rank} / {len(ranked)}")
    k2.metric("Cosine Similarity", f"{match.similarity_score_pct:.2f}%")
    k3.metric("Skill Match", f"{match.skill_match_pct:.1f}%")
    k4.metric("Predicted Category", pred.predicted_category if pred else "N/A")

    col_left, col_right = st.columns([1.2, 1.0])
    with col_left:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader(f"{resume.candidate_name}")
        st.caption(f"Resume ID: `{resume.resume_id}` | Source File: `{resume.filename}`")
        email_disp = resume.email if reveal_contact else mask_pii(resume.email, "email")
        phone_disp = resume.phone if reveal_contact else mask_pii(resume.phone, "phone")
        st.write(f"**Email:** {email_disp}  |  **Phone:** {phone_disp}")
        st.write(
            f"**Experience:** {resume.experience_years:.1f} years  |  "
            f"**Cluster:** {cluster_assign.cluster_label if cluster_assign else 'N/A'}"
        )

        st.write("**Education Details:**")
        for edu in resume.education or ["No education lines detected"]:
            st.caption(f"• {edu}")

        st.write("**Work Experience & Internships:**")
        for exp in resume.experience_summary or ["Check raw text for experience narrative"]:
            st.caption(f"• {exp}")

        st.write("**Projects:**")
        for proj in resume.projects or ["No projects section explicitly detected"]:
            st.caption(f"• {proj}")
        st.write("**Certifications:**")
        for cert in getattr(resume, "certifications", []) or ["No certifications explicitly detected"]:
            st.caption(f"• {cert}")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Skills, Eligibility & Screening Recommendation")
        st.write(
            f"**Eligibility:** `{getattr(match, 'eligibility_status', 'NEEDS MANUAL REVIEW')}` "
            f"| **Job-Match:** `{getattr(match, 'job_match_score_pct', match.similarity_score_pct):.1f}/100` "
            f"| **Resume Quality:** `{getattr(match, 'resume_quality_pct', 0):.0f}/100`"
        )
        st.write("**Matched Required Skills:**")
        render_skill_pills(match.matched_skills, variant="matched", empty_text="None matched")
        st.write("**Missing Required Skills:**")
        render_skill_pills(match.missing_skills, variant="missing", empty_text="No missing skills")
        st.write("**All Extracted Technical Skills:**")
        render_skill_pills(resume.skills, variant="neutral")

        st.write("---")
        st.write(f"**AI Advisory Indication:** {match.ai_advisory_label}")
        st.write(f"**Experience Comparison:** {match.experience_gap_note}")
        st.write(f"**Qualification Check:** {match.qualification_match_note}")
        st.markdown("</div>", unsafe_allow_html=True)

        # Manual Recruiter Override Form
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Recruiter Manual Review & Override")
        current_status_idx = (
            HUMAN_REVIEW_STATUSES.index(match.human_review_status)
            if match.human_review_status in HUMAN_REVIEW_STATUSES
            else 0
        )
        new_status = st.selectbox(
            "Shortlist Decision (Human Override)",
            options=HUMAN_REVIEW_STATUSES,
            index=current_status_idx,
        )
        notes = st.text_area(
            "Recruiter Review Notes",
            value=match.reviewer_notes,
            placeholder="Record interview notes, portfolio review, or override rationale...",
            height=90,
        )
        if st.button("Save Recruiter Decision", type="primary", use_container_width=True):
            match.human_review_status = new_status
            match.reviewer_notes = notes.strip()
            overrides = st.session_state.setdefault("review_overrides", {})
            overrides[selected_id] = {
                "status": new_status,
                "notes": match.reviewer_notes,
            }
            save_screening_snapshot(
                job_title=bundle.job_description.job_title,
                ranked_results=[m.to_dict() for m in bundle.ranked_matches],
                classification_eval=bundle.classification_evaluation.to_dict(),
            )
            st.success(f"Saved decision '{new_status}' for {resume.candidate_name}.")
        st.markdown("</div>", unsafe_allow_html=True)
