"""Page 4: Resume Analysis — NLP Preprocessing & TF-IDF Feature Inspection (Modules 1, 3, 4)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.parser import mask_pii
from ui.components import render_page_header, render_skill_pills


def render_resume_analysis() -> None:
    render_page_header(
        "Resume Analysis & NLP Pipeline",
        "Inspect structured resume parsing, step-by-step NLP text preprocessing, and TF-IDF weighted keywords.",
    )

    bundle = st.session_state.get("screening_bundle")
    resumes = st.session_state.get("resumes", [])

    if not resumes:
        st.info("No resumes loaded yet. Upload or load sample resumes on the **Upload Resumes** page.")
        return

    names = [f"{r.candidate_name} ({r.filename})" for r in resumes]
    selected_label = st.selectbox("Select Candidate Resume to Inspect", names)
    selected_idx = names.index(selected_label)
    resume = resumes[selected_idx]
    mask_enabled = st.session_state.get("mask_pii", True)

    c1, c2 = st.columns([1.15, 1.0])
    with c1:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Structured Extracted Profile")
        st.write(f"**Resume ID:** `{resume.resume_id}` | **Format:** {resume.file_type}")
        st.write(f"**Candidate:** {resume.candidate_name}")
        st.write(f"**Email:** {mask_pii(resume.email, 'email') if mask_enabled else resume.email}")
        st.write(f"**Phone:** {mask_pii(resume.phone, 'phone') if mask_enabled else resume.phone}")
        st.write(f"**Estimated Experience:** {resume.experience_years:.1f} years")
        st.write("**Extracted Technical Skills:**")
        render_skill_pills(resume.skills, variant="neutral")
        st.write("**Education:**")
        for edu in resume.education or ["Not explicitly detected"]:
            st.caption(f"• {edu}")
        st.write("**Projects:**")
        for proj in resume.projects or ["No separate project section detected"]:
            st.caption(f"• {proj}")
        st.write("**Certifications:**")
        for cert in getattr(resume, "certifications", []) or ["No certifications explicitly detected"]:
            st.caption(f"• {cert}")
        if resume.parse_warnings:
            for warn in resume.parse_warnings:
                st.warning(warn)
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("NLP Preprocessing Stages (Module 3)")
        if bundle and resume.resume_id in bundle.resume_preprocessings:
            prep = bundle.resume_preprocessings[resume.resume_id]
            st.caption(f"Active NLP Backend: **{prep.backend_used.upper()}**")
            m1, m2, m3 = st.columns(3)
            m1.metric("Raw Tokens", len(prep.tokens))
            m2.metric("After Stopwords", len(prep.filtered_tokens))
            m3.metric("Lemmatized", len(prep.lemmatized_tokens))

            with st.expander("1. Lowercased & Noise-Removed Text", expanded=False):
                st.text(prep.cleaned_text[:1200])
            with st.expander("2. Filtered & Lemmatized Tokens (Sample)", expanded=True):
                st.write(", ".join(prep.lemmatized_tokens[:60]))
        else:
            st.info("Run the screening pipeline to view NLP preprocessing and TF-IDF vectors.")

        if bundle:
            match_item = next(
                (m for m in bundle.ranked_matches if m.resume_id == resume.resume_id), None
            )
            if match_item and match_item.top_tfidf_terms:
                st.subheader("Top TF-IDF Weighted Terms (Module 4)")
                df_tfidf = pd.DataFrame(match_item.top_tfidf_terms, columns=["Term / N-gram", "TF-IDF Weight"])
                st.dataframe(df_tfidf, use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("View Extracted Raw Document Text"):
        st.text_area("Raw Text", value=resume.raw_text, height=220, disabled=True)
