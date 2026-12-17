"""Page 5: Candidate Ranking (Module 5 & Section 5 Table)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.parser import mask_pii
from src.storage import export_rankings_csv
from ui.components import render_fairness_notice, render_page_header


def render_candidate_ranking() -> None:
    render_page_header(
        "Candidate Ranking & Cosine Similarity",
        "Candidates ranked in descending order based on TF-IDF cosine similarity against the active job description.",
    )

    bundle = st.session_state.get("screening_bundle")
    if not bundle:
        st.info("Run the screening pipeline first to compute dynamic candidate rankings.")
        return

    render_fairness_notice()
    ranked = bundle.ranked_matches

    # Filter controls
    f1, f2 = st.columns([1.2, 1.0])
    with f1:
        min_sim = st.slider("Filter by Minimum Similarity Score (%)", 0.0, 100.0, 0.0, step=1.0)
    with f2:
        status_filter = st.multiselect(
            "Filter by Human Review Status",
            options=[
                "Pending Review",
                "Shortlisted (Human Verified)",
                "Hold / Further Interview",
                "Not Selected (Human Reviewed)",
            ],
            default=[],
        )

    filtered = [
        r
        for r in ranked
        if r.similarity_score_pct >= min_sim
        and (not status_filter or r.human_review_status in status_filter)
    ]

    # Exact required ranking table columns: Rank | Candidate | Skills Match | Similarity Score | Status
    st.subheader("Resume Matching Results")
    table_rows = []
    for r in filtered:
        skills_summary = ", ".join(r.matched_skills[:5]) if r.matched_skills else "No direct skill matches"
        if len(r.matched_skills) > 5:
            skills_summary += f" (+{len(r.matched_skills) - 5} more)"
        display_status = (
            r.human_review_status
            if r.human_review_status != "Pending Review"
            else f"Review ({r.ai_advisory_label})"
        )
        table_rows.append(
            {
                "Rank": r.rank,
                "Candidate": r.candidate_name,
                "Skills Match": skills_summary,
                "Similarity Score": f"{r.similarity_score_pct:.2f}%",
                "Status": display_status,
            }
        )

    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

    # Visualization + Export
    col_chart, col_export = st.columns([1.7, 1.0])
    with col_chart:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Similarity Score Comparison")
        if filtered:
            fig, ax = plt.subplots(figsize=(7.5, 4.0), dpi=115)
            ordered = list(reversed(filtered))
            names = [f"#{r.rank} {r.candidate_name}" for r in ordered]
            scores = [r.similarity_score_pct for r in ordered]
            bars = ax.barh(names, scores, color="#1E3A5F", edgecolor="#0F2744")
            for bar, score in zip(bars, scores):
                ax.text(
                    bar.get_width() + 1.0,
                    bar.get_y() + bar.get_height() / 2,
                    f"{score:.1f}%",
                    va="center",
                    fontsize=8.5,
                    color="#0F2744",
                    fontweight="bold",
                )
            ax.set_xlim(0, max(scores + [20]) + 15)
            ax.set_xlabel("Cosine Similarity Score (%)")
            ax.grid(axis="x", linestyle="--", alpha=0.35)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        else:
            st.warning("No candidates match the current filter criteria.")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_export:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Export & Profile Navigation")
        mask_enabled = st.session_state.get("mask_pii", True)
        resume_lookup = {res.resume_id: res for res in bundle.resumes}
        cluster_lookup = {a.resume_id: a.cluster_label for a in bundle.clustering.assignments}

        export_rows = []
        for r in filtered:
            res = resume_lookup.get(r.resume_id)
            pred = bundle.classifications.get(r.resume_id)
            row = r.to_dict()
            row["predicted_category"] = pred.predicted_category if pred else ""
            row["cluster_label"] = cluster_lookup.get(r.resume_id, "")
            if res:
                row["email"] = mask_pii(res.email, "email") if mask_enabled else res.email
                row["phone"] = mask_pii(res.phone, "phone") if mask_enabled else res.phone
            export_rows.append(row)

        csv_data = export_rankings_csv(export_rows, mask_pii_fields=mask_enabled)
        st.download_button(
            "Download Ranking Report (CSV)",
            data=csv_data,
            file_name="candidate_rankings.csv",
            mime="text/csv",
            use_container_width=True,
        )

        if filtered:
            jump_cand = st.selectbox(
                "Inspect Candidate Profile",
                [r.candidate_name for r in filtered],
                key="rank_jump_candidate",
            )
            if st.button("Open Selected Profile", type="primary", use_container_width=True):
                target = next(r for r in filtered if r.candidate_name == jump_cand)
                st.session_state["selected_candidate_id"] = target.resume_id
                st.session_state["current_page"] = "Candidate Profile"
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
