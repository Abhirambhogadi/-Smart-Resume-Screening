# Project Documentation: Smart Resume Screening System Using NLP and Machine Learning

## 1. Project Overview
The **Smart Resume Screening System Using NLP and Machine Learning** is an end-to-end recruitment analytics web application designed to automate resume parsing, job-requirement matching, candidate ranking, skill-gap identification, job-category classification, and resume clustering.

This implementation directly realizes the 5-layer architecture and methodology defined in the AI & ML Internship Capstone Report (*Sharp India Global Solutions Pvt Ltd / APSCHE*).

---

## 2. Layered System Architecture

```text
1. Input Layer
   ├── Multi-format Resume Upload (PDF, DOCX, TXT)
   └── Job Description Editor & Template Loader
          │
          ▼
2. Preprocessing Layer (src/parser.py, src/preprocessor.py)
   ├── Raw text extraction (pdfplumber, PyPDF2, python-docx)
   ├── Entity/section extraction (Name, Email, Phone, Education, Skills, Experience, Projects)
   └── NLP Cleaning (Lowercasing, URL/Punctuation removal, Tokenization, Stopwords, Lemmatization)
          │
          ▼
3. Feature Layer (src/feature_extractor.py)
   └── Scikit-learn TfidfVectorizer (1–2 n-grams, sublinear TF)
          │
          ▼
4. Model Layer (src/matcher.py, src/classifier.py, src/clusterer.py)
   ├── Cosine Similarity Scoring & Descending Candidate Ranking
   ├── Logistic Regression Classifier (5-Fold Stratified Cross-Validation)
   └── K-Means Clustering + PCA 2D Projection
          │
          ▼
5. Output Layer (app.py, ui/pages/*, src/storage.py)
   ├── 10-Page Recruiter Dashboard & Visualizations (Matplotlib / Seaborn)
   ├── Skill Gap Analysis & CSV/JSON Exports
   └── Human-in-the-Loop Candidate Profile Review & Override
```

---

## 3. Core Modules Implemented

| Module | File | Responsibility |
|---|---|---|
| Resume Upload & Parsing | `src/parser.py` | Extracts text from PDF/DOCX/TXT, parses contact/skills/education/experience/projects, masks PII |
| JD Management | `src/jd_manager.py` | Validates job descriptions, extracts required skills, qualifications, min experience, and keywords |
| NLP Preprocessing | `src/preprocessor.py` | Lowercasing, noise/punctuation removal, NLTK tokenization, stopword filtering, WordNet lemmatization (optional spaCy) |
| Feature Extraction | `src/feature_extractor.py` | Builds numerical TF-IDF matrix across JD + resumes and extracts top n-gram weights |
| Matching & Skill Gap | `src/matcher.py` | Computes cosine similarity, ranks candidates descending, computes matched/missing skills & experience gap |
| ML Classification | `src/classifier.py` | Trains Logistic Regression on `data/training/resume_categories.csv` with Stratified K-Fold CV |
| Resume Clustering | `src/clusterer.py` | Runs K-Means clustering, computes Silhouette Score & Inertia, renders PCA 2D scatter plots |
| Persistence & Privacy | `src/storage.py` | Safely saves uploaded files (`uploads/`), JSON snapshots (`outputs/`), and PII-safe CSV exports |
| Pipeline Orchestrator | `src/pipeline.py` | Executes all 5 layers with progress callback reporting |

---

## 4. Empirical Model Evaluation Results

### Logistic Regression Classification (`data/training/resume_categories.csv`, n = 72, 6 classes)
Evaluated via **5-Fold Stratified Cross-Validation**:
- **CV Accuracy:** 94.48% (±5.04%)
- **CV Weighted Precision:** 96.32%
- **CV Weighted Recall:** 94.48%
- **CV Weighted F1-Score:** 93.98%

Holdout Split (25% stratified test set):
- **Holdout Accuracy:** 94.44%
- **Holdout Weighted Precision:** 95.83%
- **Holdout Weighted Recall:** 94.44%
- **Holdout Weighted F1-Score:** 94.29%

### Sample Screening Run (8 Sample Resumes vs. `ml_engineer_jd.txt`)
- **Top Ranked Candidates (Cosine Similarity / Skill Match):**
  1. Aarav Sharma — 22.31% similarity | 90.91% skills | Predicted: Data Science & ML
  2. Meera Iyer — 19.28% similarity | 77.27% skills | Predicted: Data Science & ML
  3. Priya Nair — 15.60% similarity | 59.09% skills | Predicted: NLP & AI Engineering
  4. Ananya Desai — 10.83% similarity | 63.64% skills | Predicted: Data Science & ML
- **K-Means Clustering (K = 3):** Silhouette Score = 0.0413, Inertia = 4.2418

---

## 5. Fairness, Privacy & Human Review Considerations
- **No Automated Rejections:** All candidates remain visible for human review. Low similarity scores trigger a *"Needs Manual Review (Potential Non-Standard Phrasing)"* advisory label rather than rejection.
- **PII Protection:** Email addresses and phone numbers are masked by default (`a***@example.com`, `******3210`) across tables and exports unless explicitly revealed by the recruiter.
- **Input Validation:** Unsupported extensions, 0-byte files, oversized files (>10 MB), and unreadable/scanned PDFs raise clear user-facing validation errors without crashing the application.
