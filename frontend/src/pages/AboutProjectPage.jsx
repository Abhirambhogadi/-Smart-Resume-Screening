import React from "react";
import PageBanner from "../components/PageBanner";

export default function AboutProjectPage() {
  return (
    <>
      <PageBanner
        title="About the Project"
        subtitle="Smart Resume Screening System Using NLP and Machine Learning — React + FastAPI Full-Stack Architecture."
      />

      <div className="grid-2">
        <div className="card">
          <h3>Project Overview &amp; 5-Layer Architecture</h3>
          <p>
            This application automates multi-resume screening against a target job
            description following the 5-layer NLP and Machine Learning architecture
            developed during the AI &amp; ML Internship (Sharp India Global Solutions Pvt
            Ltd / APSCHE).
          </p>
          <ol className="styled-list">
            <li>
              <strong>Input Layer:</strong> Multi-format resume ingestion (PDF, DOCX, TXT)
              and Job Description management.
            </li>
            <li>
              <strong>Preprocessing Layer:</strong> Lowercasing, URL/punctuation removal,
              tokenization, stop-word removal, and lemmatization via NLTK / spaCy.
            </li>
            <li>
              <strong>Feature Layer:</strong> Scikit-learn <code>TfidfVectorizer</code>{" "}
              numerical vectorization and domain skill taxonomy extraction.
            </li>
            <li>
              <strong>Model Layer:</strong> Cosine Similarity ranking, Logistic Regression
              classification with Stratified K-Fold cross-validation, and K-Means
              clustering with PCA 2D projection.
            </li>
            <li>
              <strong>Output Layer:</strong> Interactive React + Vite Recruiter Dashboard,
              Skill Gap Analysis, and Human-in-the-Loop Candidate Profiles.
            </li>
          </ol>
        </div>

        <div className="card">
          <h3>Technology Stack &amp; Responsible AI</h3>
          <ul className="styled-list">
            <li>
              <strong>Frontend:</strong> React 18, Vite, React Router, Axios, Responsive CSS
            </li>
            <li>
              <strong>Backend:</strong> Python 3.12, FastAPI, Uvicorn, Pydantic, SQLite WAL
            </li>
            <li>
              <strong>NLP &amp; ML:</strong> NLTK, spaCy, Scikit-learn (TF-IDF, Cosine
              Similarity, Logistic Regression, K-Means), NumPy, Pandas
            </li>
            <li>
              <strong>Visualization &amp; Parsing:</strong> Matplotlib, Seaborn, pdfplumber,
              PyPDF2, python-docx
            </li>
          </ul>

          <h3 style={{ marginTop: "1rem" }}>Ethics, Privacy &amp; Fairness</h3>
          <ul className="styled-list">
            <li>
              <strong>No Automated Rejections:</strong> AI similarity scores act strictly as
              triage assistance; human recruiters finalize every shortlist decision.
            </li>
            <li>
              <strong>PII Protection:</strong> Candidate email addresses and phone numbers
              are masked by default in tables and CSV exports.
            </li>
            <li>
              <strong>Transparent Metrics:</strong> Classification accuracy, precision,
              recall, and F1-score are computed empirically via cross-validation.
            </li>
          </ul>
        </div>
      </div>
    </>
  );
}
