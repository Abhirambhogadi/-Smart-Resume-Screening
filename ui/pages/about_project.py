"""Page 10: About Project — Architecture, Methodology, and Responsible AI."""

from __future__ import annotations

import streamlit as st

from ui.components import render_page_header


def render_about_project() -> None:
    render_page_header(
        "About the Project",
        "Smart Resume Screening System Using NLP and Machine Learning — B.Tech Capstone & AI/ML Internship Architecture.",
    )

    c1, c2 = st.columns([1.2, 1.0])
    with c1:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Project Overview & Report Alignment")
        st.write(
            "This application automates multi-resume screening against a target job description "
            "following the 5-layer NLP and Machine Learning architecture developed during the "
            "AI & ML Internship (Sharp India Global Solutions Pvt Ltd / APSCHE)."
        )
        st.markdown(
            """
            **5-Layer System Architecture:**
            1. **Input Layer:** Multi-format resume ingestion (`PDF`, `DOCX`, `TXT`) and Job Description management.
            2. **Preprocessing Layer:** Lowercasing, punctuation/URL/noise removal, tokenization, stop-word removal, and lemmatization via NLTK / spaCy.
            3. **Feature Layer:** Scikit-learn `TfidfVectorizer` numerical vectorization and domain skill taxonomy extraction.
            4. **Model Layer:**
               - **Cosine Similarity** for quantitative resume-to-JD ranking.
               - **Logistic Regression** with Stratified K-Fold cross-validation for resume category classification.
               - **K-Means Clustering** with PCA 2D visualization to group similar candidate profiles.
            5. **Output Layer:** Interactive Recruiter Dashboard, Skill Gap Analysis, and Human-in-the-Loop Candidate Profiles.
            """
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Technology Stack")
        st.markdown(
            """
            - **Language:** Python 3.12
            - **Web Framework:** Streamlit
            - **NLP:** NLTK, spaCy
            - **Machine Learning:** Scikit-learn (TF-IDF, Cosine Similarity, Logistic Regression, K-Means)
            - **Data Processing:** NumPy, Pandas
            - **Visualization:** Matplotlib, Seaborn
            - **Document Parsing:** pdfplumber, PyPDF2, python-docx
            - **Testing:** pytest & Streamlit AppTest
            """
        )
        st.subheader("Ethics, Privacy & Fairness")
        st.markdown(
            """
            - **No Automated Rejections:** AI similarity scores act strictly as triage assistance; human recruiters review and finalize every shortlist decision.
            - **PII Protection:** Candidate email addresses and phone numbers are masked by default in overview tables and CSV exports.
            - **Transparent Metrics:** Classification accuracy, precision, recall, and F1-score are computed dynamically via cross-validation on the training dataset without fabricated numbers.
            """
        )
        st.markdown("</div>", unsafe_allow_html=True)
