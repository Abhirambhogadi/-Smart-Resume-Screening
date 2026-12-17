"""Central configuration, constants, and skill/category taxonomies."""

import os
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
IS_SERVERLESS = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
_TMP_RUNTIME_DIR = Path(tempfile.gettempdir()) / "smart_resume_screening"

DATA_DIR = BASE_DIR / "data"
SAMPLE_RESUMES_DIR = DATA_DIR / "sample_resumes"
JOB_DESCRIPTIONS_DIR = DATA_DIR / "job_descriptions"
TRAINING_DATA_PATH = DATA_DIR / "training" / "resume_categories.csv"

UPLOADS_DIR = Path(
    os.environ.get(
        "SRSS_UPLOADS_DIR",
        str(_TMP_RUNTIME_DIR / "uploads" if IS_SERVERLESS else BASE_DIR / "uploads"),
    )
)
OUTPUTS_DIR = Path(
    os.environ.get(
        "SRSS_OUTPUTS_DIR",
        str(_TMP_RUNTIME_DIR / "outputs" if IS_SERVERLESS else BASE_DIR / "outputs"),
    )
)
SCREENING_HISTORY_PATH = OUTPUTS_DIR / "screening_results.json"

if IS_SERVERLESS:
    os.environ.setdefault("MPLCONFIGDIR", str(_TMP_RUNTIME_DIR / "matplotlib"))

SUPPORTED_RESUME_EXTENSIONS = (".pdf", ".docx", ".txt")
MAX_FILE_SIZE_MB = 10

THEME_COLORS = {
    "primary_dark": "#0F2744",
    "primary": "#1E3A5F",
    "accent": "#2563EB",
    "background": "#F4F6F9",
    "surface": "#FFFFFF",
    "text_primary": "#1E293B",
    "text_muted": "#64748B",
    "border": "#E2E8F0",
    "success": "#15803D",
    "warning": "#B45309",
    "danger": "#B91C1C",
}

# Comprehensive technical & domain skill lexicon for deterministic, explainable extraction
SKILL_TAXONOMY: dict[str, list[str]] = {
    "Programming Languages": [
        "python", "java", "c++", "c#", "javascript", "typescript", "sql", "r",
        "go", "scala", "bash", "html", "css", "php", "kotlin", "swift",
    ],
    "AI & Machine Learning": [
        "machine learning", "deep learning", "scikit-learn", "sklearn", "tensorflow",
        "keras", "pytorch", "xgboost", "lightgbm", "logistic regression",
        "random forest", "decision tree", "svm", "k-means", "clustering",
        "classification", "regression", "cross-validation", "feature engineering",
        "model evaluation", "computer vision", "opencv", "reinforcement learning",
    ],
    "NLP & Text Analytics": [
        "nlp", "natural language processing", "nltk", "spacy", "tf-idf", "tfidf",
        "cosine similarity", "tokenization", "lemmatization", "stemming",
        "named entity recognition", "ner", "sentiment analysis", "text classification",
        "word2vec", "bert", "transformers", "hugging face", "llm", "rag",
    ],
    "Data Science & Visualization": [
        "numpy", "pandas", "matplotlib", "seaborn", "plotly", "power bi", "tableau",
        "excel", "data analysis", "data visualization", "exploratory data analysis",
        "eda", "statistics", "hypothesis testing", "a/b testing", "etl",
    ],
    "Web & Backend Frameworks": [
        "streamlit", "flask", "django", "fastapi", "react", "angular", "vue",
        "node.js", "express", "spring boot", "rest api", "graphql", "microservices",
    ],
    "Databases & Cloud / DevOps": [
        "mysql", "postgresql", "mongodb", "sqlite", "redis", "oracle",
        "aws", "azure", "gcp", "google cloud", "docker", "kubernetes",
        "git", "github", "ci/cd", "linux", "jenkins", "mlflow",
    ],
    "Document & Office Tools": [
        "pdfplumber", "pypdf2", "python-docx", "ocr", "jupyter", "google colab",
        "vs code", "agile", "scrum", "jira",
    ],
}

ALL_KNOWN_SKILLS: list[str] = sorted(
    {skill for skills in SKILL_TAXONOMY.values() for skill in skills},
    key=len,
    reverse=True,
)

# Canonical skill aliases normalized to a unified label
SKILL_ALIASES: dict[str, str] = {
    "sklearn": "scikit-learn",
    "tfidf": "tf-idf",
    "natural language processing": "nlp",
    "exploratory data analysis": "eda",
    "google cloud": "gcp",
    "ner": "named entity recognition",
}

EDUCATION_KEYWORDS: list[str] = [
    "b.tech", "b.e", "bachelor of technology", "bachelor of engineering",
    "b.sc", "bca", "m.tech", "m.sc", "mca", "mba", "master of science",
    "ph.d", "phd", "diploma", "computer science", "information technology",
    "artificial intelligence", "data science", "electronics",
]

JOB_CATEGORIES: list[str] = [
    "Data Science & ML",
    "NLP & AI Engineering",
    "Software & Backend Development",
    "Frontend & Full-Stack Development",
    "Data Analytics & BI",
    "Cloud & DevOps Engineering",
]

HUMAN_REVIEW_STATUSES: list[str] = [
    "Pending Review",
    "Shortlisted (Human Verified)",
    "Hold / Further Interview",
    "Not Selected (Human Reviewed)",
]
