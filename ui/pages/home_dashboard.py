"""Page 1: Home / Recruiter Dashboard (Module 9)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

from ui.components import render_fairness_notice, render_kpi_card, render_page_header


def render_home_dashboard() -> None:
    render_page_header(
        "Recruiter Dashboard",
        "Smart Resume Screening System Using NLP and Machine Learning — Real-time overview of candidates, skills, and model insights.",
    )

    bundle = st.session_state.get("screening_bundle")
    resumes = st.session_state.get("resumes", [])
    jd_text = st.session_state.get("jd_text", "")

    if not bundle:
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            render_kpi_card("Resumes Uploaded", str(len(resumes)), "Ready in workspace")
        with col2:
            render_kpi_card("Candidates Analyzed", "0", "Run screening to compute")
        with col3:
            render_kpi_card("Average Match", "0.0%", "Cosine similarity")
        with col4:
            render_kpi_card("Shortlisted", "0", "Human-verified / Strong Fit")
        with col5:
            render_kpi_card("Top Candidate", "—", "Pending analysis")

        st.info(
            "No screening run has been executed yet. Upload resumes (or load the included sample resumes) and configure a job description, then click **Run Screening Pipeline**."
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("Go to Upload Resumes", type="primary", use_container_width=True):
                st.session_state["current_page"] = "Upload Resumes"
                st.rerun()
        with c2:
            if st.button("Load Sample Data & Screen Now", use_container_width=True):
                st.session_state["trigger_sample_and_screen"] = True
                st.rerun()
        with c3:
            if st.button("Configure Job Description", use_container_width=True):
                st.session_state["current_page"] = "Job Description"
                st.rerun()
        return

    ranked = bundle.ranked_matches
    total_uploaded = len(resumes)
    total_analyzed = len(ranked)
    avg_match = round(float(np.mean([r.similarity_score_pct for r in ranked])), 2) if ranked else 0.0
    shortlisted_count = sum(
        1
        for r in ranked
        if r.human_review_status == "Shortlisted (Human Verified)"
        or (r.human_review_status == "Pending Review" and r.combined_match_pct >= 55.0)
    )
    top_cand = ranked[0].candidate_name if ranked else "—"
    top_score = f"{ranked[0].similarity_score_pct:.1f}% similarity" if ranked else ""

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Total Resumes Uploaded", str(total_uploaded), "PDF / DOCX / TXT")
    with k2:
        render_kpi_card("Candidates Analyzed", str(total_analyzed), "5-layer NLP + ML pipeline")
    with k3:
        render_kpi_card("Average Matching %", f"{avg_match:.1f}%", "TF-IDF Cosine Similarity")
    with k4:
        render_kpi_card("Shortlisted / Priority", str(shortlisted_count), "Incl. human-verified")
    with k5:
        render_kpi_card("Top-Ranked Candidate", top_cand, top_score)

    render_fairness_notice()

    # Job Description Summary & Top Ranking Preview
    col_jd, col_rank = st.columns([1.05, 1.95])
    with col_jd:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Active Job Description")
        st.write(f"**Role:** {bundle.job_description.job_title}")
        st.write(
            f"**Min Experience:** {bundle.job_description.min_experience_years:.1f} years"
            if bundle.job_description.min_experience_years > 0
            else "**Min Experience:** Not specified"
        )
        req_skills = bundle.job_description.required_skills
        st.write(f"**Required Skills ({len(req_skills)}):**")
        st.caption(", ".join(req_skills) if req_skills else "None detected")
        if bundle.job_description.qualifications:
            st.write("**Qualifications:**")
            for q in bundle.job_description.qualifications[:3]:
                st.caption(f"• {q}")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_rank:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Top Candidate Ranking Table")
        df_rank = pd.DataFrame(
            [
                {
                    "Rank": r.rank,
                    "Candidate": r.candidate_name,
                    "Skills Match": ", ".join(r.matched_skills[:4])
                    + (f" (+{len(r.matched_skills)-4})" if len(r.matched_skills) > 4 else ""),
                    "Similarity Score": f"{r.similarity_score_pct:.2f}%",
                    "Skill Match %": f"{r.skill_match_pct:.1f}%",
                    "Status": r.human_review_status if r.human_review_status != "Pending Review" else r.ai_advisory_label,
                }
                for r in ranked
            ]
        )
        st.dataframe(df_rank, use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Charts Row: Skill Coverage & Category Distribution
    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Candidate Similarity vs Skill Match")
        fig1, ax1 = plt.subplots(figsize=(6.2, 3.8), dpi=115)
        names = [r.candidate_name for r in ranked[:10]]
        sim_vals = [r.similarity_score_pct for r in ranked[:10]]
        skill_vals = [r.skill_match_pct for r in ranked[:10]]
        x = np.arange(len(names))
        width = 0.38
        ax1.bar(x - width / 2, sim_vals, width, label="Cosine Similarity %", color="#0F2744")
        ax1.bar(x + width / 2, skill_vals, width, label="Skill Match %", color="#2563EB")
        ax1.set_xticks(x)
        ax1.set_xticklabels(names, rotation=28, ha="right", fontsize=8.5)
        ax1.set_ylabel("Score (%)")
        ax1.set_ylim(0, 108)
        ax1.legend(fontsize=8.5)
        ax1.grid(axis="y", linestyle="--", alpha=0.35)
        fig1.tight_layout()
        st.pyplot(fig1)
        plt.close(fig1)
        st.markdown("</div>", unsafe_allow_html=True)

    with c_right:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Predicted Resume Category Distribution")
        cat_counts: dict[str, int] = {}
        for pred in bundle.classifications.values():
            cat_counts[pred.predicted_category] = cat_counts.get(pred.predicted_category, 0) + 1
        fig2, ax2 = plt.subplots(figsize=(6.2, 3.8), dpi=115)
        if cat_counts:
            cats = list(cat_counts.keys())
            vals = list(cat_counts.values())
            sns.barplot(x=vals, y=cats, ax=ax2, color="#1E3A5F")
            ax2.set_xlabel("Number of Resumes")
            ax2.set_ylabel("")
            ax2.xaxis.get_major_locator().set_params(integer=True)
            ax2.grid(axis="x", linestyle="--", alpha=0.35)
        else:
            ax2.text(0.5, 0.5, "No classification data", ha="center", va="center")
        fig2.tight_layout()
        st.pyplot(fig2)
        plt.close(fig2)
        st.markdown("</div>", unsafe_allow_html=True)
