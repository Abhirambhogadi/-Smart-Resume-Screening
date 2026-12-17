"""Page 8: K-Means Resume Clustering & Matplotlib Visualization (Module 7)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.clusterer import cluster_resumes, create_cluster_figure
from ui.components import render_page_header


def render_resume_clustering() -> None:
    render_page_header(
        "Resume Clustering (K-Means)",
        "Group similar candidate resumes into clusters based on TF-IDF feature vectors and visualize in 2D space.",
    )

    bundle = st.session_state.get("screening_bundle")
    if not bundle:
        st.info("Run the screening pipeline first to compute TF-IDF vectors and resume clusters.")
        return

    n_resumes = len(bundle.resumes)

    col_ctrl, col_metrics = st.columns([1.0, 1.8])
    with col_ctrl:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Clustering Controls")
        if n_resumes < 2:
            st.warning(
                "At least 2 resumes are required for K-Means clustering. Please upload more resumes to enable multi-cluster grouping."
            )
            requested_k = 1
        elif n_resumes == 2:
            requested_k = 2
            st.info(
                "Exactly 2 resumes uploaded — Number of Clusters (K) is automatically set to 2."
            )
        else:
            max_k = min(10, n_resumes)
            default_k = max(2, min(bundle.clustering.effective_k, max_k))
            requested_k = st.slider(
                "Number of Clusters (K)",
                min_value=2,
                max_value=max_k,
                value=default_k,
            )

        if st.button(
            "Re-Run K-Means Clustering",
            type="primary",
            use_container_width=True,
            disabled=(n_resumes < 2),
        ):
            new_clustering = cluster_resumes(
                resume_ids=[r.resume_id for r in bundle.resumes],
                candidate_names=[r.candidate_name for r in bundle.resumes],
                tfidf_matrix=bundle.tfidf_features.matrix,
                feature_names=bundle.tfidf_features.feature_names,
                requested_k=requested_k,
            )
            bundle.clustering = new_clustering
            st.session_state["screening_bundle"] = bundle
            st.success(f"Updated K-Means clustering with K={new_clustering.effective_k}.")
        st.markdown("</div>", unsafe_allow_html=True)

    clustering = bundle.clustering
    with col_metrics:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Clustering Quality Summary")
        c1, c2, c3 = st.columns(3)
        c1.metric("Effective K", clustering.effective_k)
        c2.metric(
            "Silhouette Score",
            f"{clustering.silhouette_score:.4f}" if clustering.silhouette_score is not None else "N/A",
        )
        c3.metric("K-Means Inertia", f"{clustering.inertia:.4f}")
        if clustering.note:
            st.info(clustering.note)
        st.markdown("</div>", unsafe_allow_html=True)

    c_plot, c_table = st.columns([1.35, 1.0])
    with c_plot:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Cluster Visualization (Matplotlib)")
        fig = create_cluster_figure(clustering)
        st.pyplot(fig)
        plt.close(fig)
        st.markdown("</div>", unsafe_allow_html=True)

    with c_table:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Cluster Groups & Top Keywords")
        summary_rows = [
            {
                "Cluster": s.cluster_label,
                "Candidates": s.size,
                "Members": ", ".join(s.members),
                "Top Keywords": ", ".join(s.top_keywords),
            }
            for s in clustering.summaries
        ]
        st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

        st.subheader("Candidate Assignments")
        assign_rows = [
            {
                "Candidate": a.candidate_name,
                "Cluster": a.cluster_label,
                "PC1": a.x_coord,
                "PC2": a.y_coord,
            }
            for a in clustering.assignments
        ]
        st.dataframe(pd.DataFrame(assign_rows), use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)
