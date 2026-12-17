"""Page 7: Machine Learning Resume Classification & Evaluation (Module 6)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

from src.classifier import ResumeCategoryClassifier
from ui.components import render_page_header


def render_resume_classification() -> None:
    render_page_header(
        "Resume Classification (Logistic Regression)",
        "Categorize uploaded resumes into job domains and inspect actual cross-validation metrics.",
    )

    bundle = st.session_state.get("screening_bundle")

    col_top1, col_top2 = st.columns([1.4, 1.0])
    with col_top2:
        cv_folds = st.slider("Stratified K-Fold Splits", min_value=2, max_value=6, value=5)
        retrain_clicked = st.button("Train & Re-Evaluate Logistic Regression", type="primary", use_container_width=True)

    if retrain_clicked or st.session_state.get("classifier_eval") is None:
        clf = ResumeCategoryClassifier()
        eval_res = clf.train_and_evaluate(cv_folds=cv_folds)
        st.session_state["classifier_obj"] = clf
        st.session_state["classifier_eval"] = eval_res
        if retrain_clicked:
            st.success(f"Evaluated Logistic Regression with {eval_res.cv_folds}-fold Stratified Cross-Validation.")

    eval_res = (
        bundle.classification_evaluation
        if bundle and not retrain_clicked
        else st.session_state.get("classifier_eval")
    )

    with col_top1:
        if eval_res:
            st.markdown('<div class="panel-card">', unsafe_allow_html=True)
            st.subheader(
                f"Empirical Evaluation Metrics ({eval_res.cv_folds}-Fold Stratified CV, n={eval_res.dataset_size} resumes)"
            )
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("CV Accuracy", f"{eval_res.cv_accuracy_mean:.2f}%", f"±{eval_res.cv_accuracy_std:.2f}%")
            k2.metric("CV Precision", f"{eval_res.cv_precision_weighted:.2f}%")
            k3.metric("CV Recall", f"{eval_res.cv_recall_weighted:.2f}%")
            k4.metric("CV F1-Score", f"{eval_res.cv_f1_weighted:.2f}%")
            st.caption(
                f"Holdout Split Metrics — Accuracy: {eval_res.holdout_accuracy:.2f}% | "
                f"Precision: {eval_res.holdout_precision_weighted:.2f}% | "
                f"Recall: {eval_res.holdout_recall_weighted:.2f}% | "
                f"F1-Score: {eval_res.holdout_f1_weighted:.2f}%"
            )
            st.markdown("</div>", unsafe_allow_html=True)

    # Uploaded Resume Predictions
    if bundle and bundle.classifications:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Predicted Job Categories for Uploaded Resumes")
        pred_rows = []
        for match in bundle.ranked_matches:
            pred = bundle.classifications.get(match.resume_id)
            if pred:
                top_alt = list(pred.class_probabilities.items())[:3]
                pred_rows.append(
                    {
                        "Rank": match.rank,
                        "Candidate": pred.candidate_name,
                        "Predicted Job Category": pred.predicted_category,
                        "Confidence": f"{pred.confidence_pct:.2f}%",
                        "Top 3 Class Probabilities": " | ".join(
                            f"{cat}: {p:.1f}%" for cat, p in top_alt
                        ),
                    }
                )
        st.dataframe(pd.DataFrame(pred_rows), use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.info("Upload resumes and run the screening pipeline to view predicted categories for candidates.")

    # Confusion Matrix & Per-Class Report
    if eval_res:
        c_cm, c_rep = st.columns([1.15, 1.0])
        with c_cm:
            st.markdown('<div class="panel-card">', unsafe_allow_html=True)
            st.subheader("Holdout Confusion Matrix")
            cm_arr = np.array(eval_res.confusion_matrix)
            short_labels = [c.split("&")[0].strip() for c in eval_res.classes]
            fig, ax = plt.subplots(figsize=(6.0, 4.6), dpi=115)
            sns.heatmap(
                cm_arr,
                annot=True,
                fmt="d",
                cmap="Blues",
                xticklabels=short_labels,
                yticklabels=short_labels,
                ax=ax,
            )
            ax.set_xlabel("Predicted Category")
            ax.set_ylabel("Actual Category")
            plt.xticks(rotation=25, ha="right", fontsize=8)
            plt.yticks(rotation=0, fontsize=8)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
            st.markdown("</div>", unsafe_allow_html=True)

        with c_rep:
            st.markdown('<div class="panel-card">', unsafe_allow_html=True)
            st.subheader("Per-Class Classification Report")
            rep_rows = []
            for cls_name in eval_res.classes:
                stats = eval_res.per_class_report.get(cls_name, {})
                rep_rows.append(
                    {
                        "Category": cls_name,
                        "Precision": f"{stats.get('precision', 0)*100:.1f}%",
                        "Recall": f"{stats.get('recall', 0)*100:.1f}%",
                        "F1-Score": f"{stats.get('f1-score', 0)*100:.1f}%",
                        "Support": int(stats.get("support", 0)),
                    }
                )
            st.dataframe(pd.DataFrame(rep_rows), use_container_width=True, hide_index=True)
            st.markdown("</div>", unsafe_allow_html=True)
