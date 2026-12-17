"""Page 6: Skill Gap Analysis (Module 8)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from ui.components import render_page_header, render_skill_pills


def render_skill_gap_analysis() -> None:
    render_page_header(
        "Skill Gap Analysis",
        "Compare required skills, matched skills, missing skills, qualifications, and experience across candidates.",
    )

    bundle = st.session_state.get("screening_bundle")
    if not bundle:
        st.info("Run the screening pipeline first to generate skill-gap insights.")
        return

    ranked = bundle.ranked_matches
    jd = bundle.job_description

    cand_names = [f"#{r.rank} {r.candidate_name} ({r.skill_match_pct:.1f}% skills)" for r in ranked]
    selected_label = st.selectbox("Select Candidate for Detailed Skill Gap Breakdown", cand_names)
    selected_match = ranked[cand_names.index(selected_label)]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Required Skills", len(jd.required_skills))
    m2.metric("Matched Skills", len(selected_match.matched_skills))
    m3.metric("Missing Skills", len(selected_match.missing_skills))
    m4.metric("Skill Match %", f"{selected_match.skill_match_pct:.1f}%")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Matched Skills")
        render_skill_pills(selected_match.matched_skills, variant="matched", empty_text="No required skills matched.")
        st.subheader("Additional Candidate Skills")
        render_skill_pills(selected_match.extra_skills, variant="neutral", empty_text="None beyond JD requirements.")
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Missing Skills (Gap)")
        render_skill_pills(selected_match.missing_skills, variant="missing", empty_text="Zero missing skills!")
        st.subheader("Experience & Qualification Comparison")
        st.write(f"**Experience:** {selected_match.experience_gap_note}")
        st.write(f"**Qualification:** {selected_match.qualification_match_note}")
        st.markdown("</div>", unsafe_allow_html=True)

    # Multi-candidate skill heatmap / matrix
    if jd.required_skills:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Skill Coverage Matrix Across All Candidates")
        skills_to_plot = jd.required_skills[:16]
        matrix_data = []
        for r in ranked:
            cand_skills = set(r.matched_skills)
            matrix_data.append([1 if s in cand_skills else 0 for s in skills_to_plot])

        arr = np.array(matrix_data)
        fig, ax = plt.subplots(figsize=(min(11, max(6.5, len(skills_to_plot) * 0.65)), max(3.5, len(ranked) * 0.55)), dpi=115)
        cmap = plt.matplotlib.colors.ListedColormap(["#FEE2E2", "#15803D"])
        ax.imshow(arr, cmap=cmap, aspect="auto", vmin=0, vmax=1)
        ax.set_xticks(np.arange(len(skills_to_plot)))
        ax.set_xticklabels(skills_to_plot, rotation=35, ha="right", fontsize=8.5)
        ax.set_yticks(np.arange(len(ranked)))
        ax.set_yticklabels([r.candidate_name for r in ranked], fontsize=8.5)
        for i in range(arr.shape[0]):
            for j in range(arr.shape[1]):
                ax.text(
                    j,
                    i,
                    "✓" if arr[i, j] == 1 else "✗",
                    ha="center",
                    va="center",
                    color="#FFFFFF" if arr[i, j] == 1 else "#991B1B",
                    fontsize=9,
                    fontweight="bold",
                )
        ax.set_title("Green (✓) = Matched Skill | Red (✗) = Missing Skill", fontsize=10, color="#0F2744")
        fig.tight_layout()
        st.pyplot(fig)
        plt.close(fig)
        st.markdown("</div>", unsafe_allow_html=True)

    st.subheader("All Candidates Skill Gap Summary")
    df_gap = pd.DataFrame(
        [
            {
                "Rank": r.rank,
                "Candidate": r.candidate_name,
                "Skill Match %": f"{r.skill_match_pct:.1f}%",
                "Matched Skills": ", ".join(r.matched_skills),
                "Missing Skills": ", ".join(r.missing_skills),
                "Experience Note": r.experience_gap_note,
            }
            for r in ranked
        ]
    )
    st.dataframe(df_gap, use_container_width=True, hide_index=True)
