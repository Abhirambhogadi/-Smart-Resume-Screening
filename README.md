# Smart Resume Screening System Using NLP and Machine Learning

An end-to-end intelligent recruitment web application built with **Python**, **Streamlit**, **NLTK / spaCy**, **Scikit-learn**, **NumPy**, **Pandas**, **Matplotlib**, and **Seaborn**.  
Developed following the 5-layer NLP & Machine Learning architecture described in the AI & ML Internship Report (*Sharp India Global Solutions Pvt Ltd / APSCHE*).

---

## Key Features & Modules

1. **Resume Upload & Multi-Format Parsing (`src/parser.py`)**:
   - Drag-and-drop multiple resumes in **PDF** (`pdfplumber` + `PyPDF2` fallback), **DOCX** (`python-docx`), and **TXT** formats.
   - Extracts candidate name, email, phone number, education, technical skills, work experience, and projects.
   - Handles invalid/corrupted/empty files gracefully and supports PII masking.
2. **Job Description Management (`src/jd_manager.py`)**:
   - Interactive JD editor with pre-built templates (`data/job_descriptions/`).
   - Extracts job title, required skills, qualifications, minimum experience, and important NLP keywords.
3. **NLP Text Preprocessing (`src/preprocessor.py`)**:
   - Lowercasing, punctuation/URL/noise removal, tokenization, stop-word removal, and lemmatization (NLTK primary, optional spaCy backend).
4. **TF-IDF Feature Extraction (`src/feature_extractor.py`)**:
   - Converts the Job Description and uploaded resumes into numerical TF-IDF vectors (`TfidfVectorizer`) and surfaces top weighted n-grams.
5. **Cosine Similarity Matching & Ranking (`src/matcher.py`)**:
   - Dynamically computes cosine similarity between the Job Description vector and each resume vector, ranking candidates from highest to lowest.
6. **Machine Learning Classification (`src/classifier.py`)**:
   - Trains a **Logistic Regression** classifier over TF-IDF features to categorize resumes across 6 job domains, evaluated using **Stratified K-Fold Cross-Validation** (Accuracy, Precision, Recall, F1-Score, and Confusion Matrix).
7. **K-Means Resume Clustering (`src/clusterer.py`)**:
   - Groups similar resumes into clusters using **K-Means**, computes Silhouette Score & Inertia, and visualizes clusters in 2D via PCA + Matplotlib.
8. **Skill Gap Analysis (`src/matcher.py`)**:
   - Displays required skills, matched skills, missing skills, skill match %, qualification alignment, and experience comparison.
9. **Recruiter Dashboard & Candidate Profiles (`app.py`, `ui/pages/`)**:
   - 10-page dark-blue/white/light-grey dashboard with KPI cards, interactive charts, CSV export, and human-in-the-loop shortlist override persistence (`outputs/screening_results.json`).

---

## Project Structure

```text
Smart Resume Screening System/
├── app.py                              # Main Streamlit entry point (10-page navigation)
├── pytest.ini                          # Pytest configuration
├── requirements.txt                    # Python dependencies
├── README.md                           # Setup & execution instructions
├── data/
│   ├── job_descriptions/               # Sample JD templates
│   ├── sample_resumes/                 # Sample PDF, DOCX, and TXT resumes
│   └── training/resume_categories.csv  # Labeled resume dataset for Logistic Regression
├── docs/
│   ├── PROJECT_DOCUMENTATION.md        # Architecture, methodology, and fairness notes
│   └── screenshots/                    # Visual previews of the running application
├── notebooks/
│   └── smart_resume_screening_pipeline.ipynb
├── scripts/
│   └── generate_samples.py             # Generates sample resumes & training CSV
├── src/
│   ├── config.py
│   ├── parser.py
│   ├── jd_manager.py
│   ├── preprocessor.py
│   ├── feature_extractor.py
│   ├── matcher.py
│   ├── classifier.py
│   ├── clusterer.py
│   ├── storage.py
│   └── pipeline.py
├── ui/
│   ├── styles.py
│   ├── components.py
│   └── pages/                          # 10 page modules
├── tests/                              # Unit, ML evaluation, and Streamlit E2E tests
├── uploads/                            # Safely persisted uploaded resumes
└── outputs/                            # Exported screening snapshots
```

---

## Setup & Execution Instructions (Windows / VS Code)

### 1. Open Project in VS Code
1. Open **VS Code**.
2. Go to **File → Open Folder...** and select `Smart Resume Screening System`.
3. Open the integrated terminal in VS Code (**Ctrl + `**).

### 2. Create & Activate Virtual Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Download NLTK Data (First Run)
```powershell
python -c "import nltk; [nltk.download(p) for p in ('punkt','punkt_tab','stopwords','wordnet','omw-1.4')]"
```
*(Optional, for spaCy mode)*:
```powershell
python -m spacy download en_core_web_sm
```

### 5. Generate Sample Resumes & Training Data (Already Included, Re-runnable)
```powershell
python scripts\generate_samples.py
```

### 6. Run Tests
```powershell
pytest -v
```

### 7. Launch the Cross-Platform Web Application (Recommended — Auth, Multi-User API & Responsive UI)
```powershell
uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```
Open `http://localhost:8000` in Chrome, Edge, Firefox, Safari, or Opera (or `http://<LAN-IP>:8000` from Android / iPhone).  
See [docs/CLOUD_DEPLOYMENT.md](docs/CLOUD_DEPLOYMENT.md) for Render, Docker, and cloud deployment instructions.

*(Alternative Streamlit Dashboard)*:
```powershell
streamlit run app.py
```

---

## Ethics, Privacy & Fairness
- **Human-in-the-Loop Decisions:** AI similarity scores and predicted categories assist recruiter triage only; no candidate is automatically rejected based solely on automated scores.
- **PII Protection:** Candidate emails and phone numbers are masked by default in overview tables and CSV exports, with explicit opt-in reveal on the Candidate Profile page.
