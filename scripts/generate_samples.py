"""Generate realistic sample resumes (PDF, DOCX, TXT) and labeled training data."""

from __future__ import annotations

import csv
from pathlib import Path
import sys

from docx import Document
from fpdf import FPDF

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.config import JOB_DESCRIPTIONS_DIR, SAMPLE_RESUMES_DIR, TRAINING_DATA_PATH


SAMPLE_RESUMES = [
    {
        "filename": "aarav_sharma_ml_engineer.pdf",
        "format": "pdf",
        "content": """Aarav Sharma
Email: aarav.sharma@example.com | Phone: +91 98765 43210 | Location: Hyderabad, India

SUMMARY
Aspiring Machine Learning & NLP Engineer with 2 years of experience building predictive analytics pipelines, resume screening models, and REST APIs in Python.

EDUCATION
B.Tech in Computer Science and Engineering (AI & ML), JNTU Hyderabad (2020 - 2024) - CGPA: 8.8/10

TECHNICAL SKILLS
Python, Scikit-learn, NLTK, spaCy, TF-IDF, Cosine Similarity, Logistic Regression, K-Means, Pandas, NumPy, Matplotlib, Seaborn, Streamlit, Flask, SQL, Git, Docker

EXPERIENCE
AI/ML Intern - Sharp India Global Solutions Pvt Ltd (2024 - Present, 1.5 years)
- Built an end-to-end Smart Resume Screening System using NLTK preprocessing, TF-IDF vectorization, cosine similarity, Logistic Regression, and K-Means clustering.
- Evaluated classification models with 5-fold cross-validation achieving strong precision and recall.
Data Science Trainee - TechNova Analytics (2023 - 2024, 0.5 years)
- Performed exploratory data analysis (EDA), feature engineering, and customer churn prediction using Scikit-learn and Pandas.

PROJECTS
Smart Resume Screening System Using NLP and ML: Automated PDF/DOCX parsing, skill gap analysis, and Streamlit recruiter dashboard.
Customer Sentiment Analyzer: Text classification pipeline with TF-IDF and Logistic Regression deployed on Flask.
""",
    },
    {
        "filename": "priya_nair_nlp_specialist.pdf",
        "format": "pdf",
        "content": """Priya Nair
Email: priya.nair@example.com | Phone: +91 91234 56789 | Location: Bengaluru, India

PROFILE
NLP Specialist and Machine Learning Developer with 3 years of experience in document parsing, named entity recognition, text classification, and deep learning.

EDUCATION
M.Tech in Data Science and Artificial Intelligence, IIIT Bangalore (2021 - 2023)
B.E in Computer Science, VTU Belagavi (2017 - 2021)

SKILLS
Python, NLP, NLTK, spaCy, BERT, Transformers, Hugging Face, PyTorch, Scikit-learn, TF-IDF, Cosine Similarity, Logistic Regression, FastAPI, Streamlit, Docker, PostgreSQL, Git

WORK EXPERIENCE
Machine Learning Engineer - LexiCore AI (2023 - Present, 2.5 years)
- Designed automated candidate parsing and semantic matching services using spaCy, TF-IDF, and Transformer embeddings.
- Deployed NLP inference microservices using FastAPI and Docker on AWS.
NLP Research Intern - CogniText Labs (2022 - 2023, 0.5 years)
- Implemented tokenization, lemmatization, and multi-class document categorization benchmarks.

PROJECTS
Automated Resume & JD Matcher: Built hybrid TF-IDF + cosine similarity ranking engine with skill-gap reporting.
Medical Abstract Classifier: Fine-tuned BERT and Logistic Regression baselines with cross-validation.
""",
    },
    {
        "filename": "rohan_verma_backend_dev.pdf",
        "format": "pdf",
        "content": """Rohan Verma
Email: rohan.verma@example.com | Phone: +91 99887 76655 | Location: Pune, India

OBJECTIVE
Backend Software Engineer with 2.5 years of experience designing scalable APIs, relational databases, and cloud deployments.

EDUCATION
B.Tech in Information Technology, Pune Institute of Computer Technology (2018 - 2022)

TECHNICAL SKILLS
Python, Java, Spring Boot, Flask, FastAPI, Django, PostgreSQL, MySQL, MongoDB, Redis, Docker, Kubernetes, AWS, Git, CI/CD, Linux, REST API

EXPERIENCE
Software Engineer - FinStack Technologies (2022 - Present, 2.5 years)
- Engineered high-throughput REST APIs using Python FastAPI and Java Spring Boot serving 50k+ daily requests.
- Managed PostgreSQL schema migrations, Redis caching, and CI/CD pipelines with Docker and GitHub Actions.

PROJECTS
Distributed Task Queue Service: Built asynchronous job scheduler with FastAPI, Redis, and Docker.
E-Commerce Order Microservice: Implemented Spring Boot REST API with MySQL and unit tests.
""",
    },
    {
        "filename": "sneha_kulkarni_data_analyst.docx",
        "format": "docx",
        "content": """Sneha Kulkarni
Email: sneha.kulkarni@example.com | Phone: +91 98111 22334

SUMMARY
Detail-oriented Data Analyst with 2 years of experience in SQL querying, Power BI dashboards, Excel modeling, and Python data visualization.

EDUCATION
B.Sc in Statistics and Data Analytics, University of Mumbai (2019 - 2022)

SKILLS
Python, SQL, MySQL, Pandas, NumPy, Matplotlib, Seaborn, Power BI, Tableau, Excel, EDA, Statistics, Hypothesis Testing, A/B Testing, ETL, Git

WORK EXPERIENCE
Data Analyst - RetailPulse Insights (2023 - Present, 2 years)
- Automated weekly KPI reporting using Python Pandas, SQL, and Power BI dashboards.
- Conducted A/B testing and hypothesis testing for e-commerce conversion optimization.

PROJECTS
Sales Forecasting & Cohort Dashboard: Built interactive Power BI and Seaborn visual reports over 1M+ rows.
Supply Chain ETL Pipeline: Cleaned and aggregated logistics CSV feeds using Python and SQL.
""",
    },
    {
        "filename": "karthik_reddy_fullstack.docx",
        "format": "docx",
        "content": """Karthik Reddy
Email: karthik.reddy@example.com | Phone: +91 97001 11223

PROFESSIONAL SUMMARY
Full-Stack Web Developer with 3 years of experience building responsive React applications and Node.js / Python Flask backends.

EDUCATION
B.Tech in Computer Science and Engineering, NIT Warangal (2018 - 2022)

SKILLS
JavaScript, TypeScript, React, HTML, CSS, Node.js, Express, Python, Flask, MongoDB, PostgreSQL, REST API, GraphQL, Git, Docker, AWS

EXPERIENCE
Full-Stack Developer - CloudCraft Studio (2022 - Present, 3 years)
- Built multi-tenant SaaS recruiter portals using React, TypeScript, and Node.js Express APIs.
- Integrated Python Flask analytics endpoints and PostgreSQL persistence.

PROJECTS
Job Portal Web Application: Developed role-based candidate tracking system with React and Flask.
Real-Time Analytics UI: Created responsive dashboards with REST API integration and automated tests.
""",
    },
    {
        "filename": "meera_iyer_ml_fresher.docx",
        "format": "docx",
        "content": """Meera Iyer
Email: meera.iyer@example.com | Phone: +91 94455 66778

CAREER OBJECTIVE
B.Tech Computer Science graduate passionate about Machine Learning, NLP, and Python web applications, seeking an entry-level AI/ML Engineer role.

EDUCATION
B.Tech in Computer Science (Data Science Specialization), Anna University (2021 - 2025) - 8.9 CGPA

TECHNICAL SKILLS
Python, Scikit-learn, NLTK, Pandas, NumPy, Matplotlib, Seaborn, TF-IDF, Cosine Similarity, Logistic Regression, K-Means, Streamlit, pdfplumber, python-docx, Git, Jupyter

INTERNSHIP
AI & ML Intern - Sharp India Global Solutions Pvt Ltd (2025, 0.5 years)
- Developed capstone project on Smart Resume Screening System using TF-IDF, cosine similarity, Logistic Regression, and K-Means clustering.
- Built Jupyter notebooks for model evaluation (accuracy, precision, recall, F1-score, cross-validation).

PROJECTS
Smart Resume Screening System: Parsed PDF/DOCX resumes and ranked candidates against job descriptions.
Fake News Detection Classifier: Trained Logistic Regression and SVM models on NLTK-preprocessed news corpora.
""",
    },
    {
        "filename": "vikram_joshi_devops.txt",
        "format": "txt",
        "content": """Vikram Joshi
Email: vikram.joshi@example.com | Phone: +91 98220 33445

SUMMARY
Cloud & DevOps Engineer with 4 years of experience automating Kubernetes deployments, AWS infrastructure, and CI/CD pipelines.

EDUCATION
B.E in Electronics and Communication, BMS College of Engineering (2017 - 2021)

SKILLS
AWS, Azure, GCP, Docker, Kubernetes, Linux, Bash, Python, CI/CD, Jenkins, Git, GitHub, MLflow, PostgreSQL, Monitoring

EXPERIENCE
DevOps Engineer - ScaleGrid Cloud (2022 - Present, 3 years)
- Automated containerized ML and web workloads on AWS EKS (Kubernetes) and Docker.
- Built Jenkins and GitHub Actions CI/CD workflows reducing deployment time by 45%.
Junior Systems Engineer - InfraCore (2021 - 2022, 1 year)
- Managed Linux servers, bash automation scripts, and cloud backup policies.

PROJECTS
Zero-Downtime K8s Deployment Pipeline: Automated multi-stage Docker builds and canary rollouts.
ML Model Serving Infrastructure: Containerized Scikit-learn and FastAPI services with health checks.
""",
    },
    {
        "filename": "ananya_desai_ds_generalist.txt",
        "format": "txt",
        "content": """Ananya Desai
Email: ananya.desai@example.com | Phone: +91 98330 44556

SUMMARY
Data Scientist with 2 years of experience in machine learning, statistical modeling, Python, and interactive visualization.

EDUCATION
M.Sc in Data Science, Christ University Bengaluru (2021 - 2023)
B.Sc in Mathematics, Fergusson College Pune (2018 - 2021)

SKILLS
Python, Scikit-learn, TensorFlow, Keras, Pandas, NumPy, Matplotlib, Seaborn, SQL, K-Means, Random Forest, XGBoost, Logistic Regression, Cross-Validation, EDA, Streamlit, Git

EXPERIENCE
Junior Data Scientist - InsightSphere Analytics (2023 - Present, 2 years)
- Built demand forecasting and customer segmentation models using K-Means clustering and XGBoost.
- Created executive Streamlit dashboards displaying model metrics and feature importance.

PROJECTS
Credit Risk Prediction Engine: Trained Logistic Regression and Random Forest with Stratified K-Fold cross-validation.
Retail Customer Segmentation: Applied TF-IDF on product reviews and K-Means clustering for marketing personas.
""",
    },
]


TRAINING_TEMPLATES: dict[str, list[str]] = {
    "Data Science & ML": [
        "Machine Learning Engineer skilled in Python Scikit-learn Pandas NumPy feature engineering cross-validation Logistic Regression Random Forest XGBoost model evaluation Streamlit.",
        "Data Scientist with M.Sc Data Science experience in regression classification K-Means clustering Matplotlib Seaborn EDA hyperparameter tuning Scikit-learn TensorFlow.",
        "AI ML Intern built predictive modeling pipelines using Scikit-learn NumPy Pandas Jupyter Notebook Logistic Regression decision tree cross validation F1 score.",
        "Applied ML Engineer working on credit risk scoring LightGBM XGBoost feature selection Python SQL model deployment MLflow Matplotlib.",
        "Junior Data Scientist experienced in supervised unsupervised learning K-Means PCA Scikit-learn Python Pandas statistical modeling hypothesis testing.",
        "Deep Learning and ML Specialist proficient in TensorFlow Keras PyTorch Scikit-learn computer vision OpenCV Python NumPy model evaluation.",
        "Predictive Analytics Developer building churn and fraud detection models in Python Scikit-learn Logistic Regression Random Forest precision recall.",
        "Machine Learning Researcher focused on tabular data feature engineering ensemble learning cross-validation Scikit-learn Matplotlib Seaborn.",
        "ML Capstone Developer implemented classification and clustering algorithms in Python Scikit-learn Pandas NumPy Jupyter Google Colab.",
        "Quantitative Data Scientist strong in Python R statistics regression clustering TensorFlow Keras Scikit-learn A/B testing.",
        "AI Engineer experienced in training evaluating and deploying Scikit-learn and PyTorch models using Flask FastAPI Docker.",
        "Data Science Associate skilled in exploratory data analysis Pandas NumPy Scikit-learn K-Means clustering anomaly detection.",
    ],
    "NLP & AI Engineering": [
        "NLP Engineer specializing in NLTK spaCy TF-IDF cosine similarity tokenization lemmatization text classification Logistic Regression Python.",
        "Natural Language Processing Developer experienced with BERT Transformers Hugging Face named entity recognition NER sentiment analysis PyTorch.",
        "AI NLP Specialist built smart resume screening system using pdfplumber python-docx NLTK preprocessing TF-IDF vectors cosine similarity.",
        "Conversational AI and LLM Engineer skilled in RAG vector search Transformers spaCy FastAPI Python prompt engineering text mining.",
        "Computational Linguist and ML Engineer working on document parsing OCR text cleaning lemmatization stopword removal Scikit-learn.",
        "NLP Data Scientist proficient in Word2Vec TF-IDF topic modeling K-Means document clustering NLTK spaCy Python Streamlit.",
        "Text Analytics Engineer developed automated ticket routing classifier with Logistic Regression TF-IDF cross-validation precision recall F1.",
        "Applied NLP Researcher experienced in semantic similarity cosine similarity sentence transformers Hugging Face PyTorch FastAPI.",
        "Resume Parsing & Information Extraction Developer using regex spaCy NER NLTK pdfplumber PyPDF2 python-docx Python.",
        "Generative AI & NLP Engineer building document intelligence pipelines with LLMs Transformers spaCy Python REST API.",
        "Speech and Text AI Engineer skilled in sequence modeling PyTorch Hugging Face tokenization lemmatization NLTK.",
        "Document AI Specialist automating contract classification and skill gap extraction with TF-IDF Scikit-learn spaCy.",
    ],
    "Software & Backend Development": [
        "Backend Software Engineer proficient in Python FastAPI Flask Django PostgreSQL MySQL Redis REST API microservices Docker.",
        "Java Backend Developer experienced in Spring Boot Hibernate microservices Oracle SQL REST API unit testing Git CI/CD.",
        "Senior Backend Engineer building scalable distributed systems in Go Python PostgreSQL MongoDB Redis Kafka Linux.",
        "Software Development Engineer skilled in C++ Java Python data structures algorithms SQL REST API system design Git.",
        "API Platform Engineer developing high-throughput FastAPI and Django backends with PostgreSQL SQLite authentication Docker.",
        "Python Backend Developer creating ETL services RESTful APIs Flask SQLAlchemy MySQL pytest GitHub Actions.",
        "Enterprise Java Developer experienced in Spring Boot REST API microservices Jenkins Docker SQL Server agile scrum.",
        "Systems Software Engineer working in Python C++ Linux bash scripting database optimization PostgreSQL Redis.",
        "Backend Application Developer building payment and order APIs using Node.js Express MongoDB PostgreSQL REST API.",
        "Core Software Engineer focused on backend architecture caching Redis relational databases MySQL automated testing.",
        "Cloud-Native Backend Developer using Python FastAPI Go Kubernetes Docker gRPC REST API PostgreSQL.",
        "Junior Software Engineer skilled in Python Java SQL OOP REST API Flask Git debugging.",
    ],
    "Frontend & Full-Stack Development": [
        "Full-Stack Developer experienced in React TypeScript JavaScript HTML CSS Node.js Express MongoDB REST API Git.",
        "Frontend Engineer building responsive UI dashboards using React Redux TypeScript Tailwind CSS HTML5 CSS3.",
        "MERN Stack Developer skilled in MongoDB Express React Node.js JavaScript REST API GraphQL JWT authentication.",
        "Python Full-Stack Developer combining React frontend with Flask Django backend PostgreSQL Docker Git.",
        "UI/UX and Frontend Web Developer proficient in Angular TypeScript JavaScript HTML CSS responsive web design.",
        "Full-Stack Software Engineer building SaaS recruitment portals with React Next.js Node.js PostgreSQL GraphQL.",
        "Web Application Developer experienced in Vue.js JavaScript HTML CSS PHP MySQL REST API Git.",
        "Senior Frontend Architect optimizing React TypeScript web performance accessibility testing CI/CD.",
        "Full-Stack Engineer creating interactive analytics portals using React TypeScript Python FastAPI PostgreSQL.",
        "JavaScript Developer experienced in React Node.js Express TypeScript CSS3 automated browser testing.",
        "Web Developer skilled in HTML CSS JavaScript React Bootstrap Python Flask SQLite.",
        "Product Full-Stack Engineer building responsive customer dashboards React GraphQL Node.js Docker.",
    ],
    "Data Analytics & BI": [
        "Data Analyst skilled in SQL Power BI Tableau Excel Python Pandas NumPy Matplotlib Seaborn KPI dashboards.",
        "Business Intelligence Analyst creating executive Power BI reports DAX SQL Server ETL data warehousing.",
        "Reporting & Data Analyst experienced in exploratory data analysis EDA Matplotlib Seaborn Excel pivot tables SQL.",
        "Product Data Analyst conducting A/B testing hypothesis testing funnel analysis SQL Python Pandas Tableau.",
        "Marketing Analytics Specialist proficient in Google Analytics SQL Excel Power BI cohort segmentation visualization.",
        "Financial Data Analyst skilled in SQL Oracle Excel Python Pandas statistical analysis variance reporting.",
        "Operations Analyst automating weekly KPI dashboards with Python ETL MySQL Power BI Seaborn.",
        "Senior BI Developer designing star schemas ETL pipelines SQL Tableau Power BI data governance.",
        "Junior Data Analyst trained in Python Pandas NumPy Matplotlib Seaborn SQL Excel statistics.",
        "Healthcare Data Analyst performing cohort queries SQL Python visualization Tableau data cleaning.",
        "E-Commerce Insights Analyst analyzing conversion metrics A/B testing SQL Power BI Python.",
        "MIS & Data Visualization Analyst building automated Excel and Tableau reports from MySQL databases.",
    ],
    "Cloud & DevOps Engineering": [
        "DevOps Engineer experienced in AWS Docker Kubernetes Terraform CI/CD Jenkins GitHub Actions Linux Bash.",
        "Cloud Infrastructure Engineer managing Azure GCP Kubernetes clusters automated deployments monitoring.",
        "Site Reliability Engineer SRE skilled in Linux Python Bash Kubernetes Prometheus Grafana Docker AWS.",
        "MLOps & Cloud Engineer deploying ML models with Docker Kubernetes MLflow FastAPI CI/CD AWS.",
        "Cloud Architect designing high-availability VPC IAM EKS Kubernetes Terraform pipelines on AWS.",
        "Build and Release Engineer automating CI/CD Jenkins GitLab CI Docker container registries Linux.",
        "Platform Engineer managing multi-cluster Kubernetes Helm charts AWS GCP security compliance.",
        "Junior Cloud DevOps Engineer skilled in Linux shell scripting Bash Git Docker AWS EC2 S3.",
        "Infrastructure Automation Engineer using Ansible Terraform Python Bash AWS CI/CD pipelines.",
        "Kubernetes Administrator CKA managing containerized microservices Docker networking monitoring.",
        "Cloud Operations Specialist supporting Azure VMs Kubernetes backups incident response Linux.",
        "DevSecOps Engineer integrating container scanning CI/CD pipelines GitHub Actions Docker AWS.",
    ],
}


def write_pdf(path: Path, text: str) -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10.5)
    for line in text.splitlines():
        pdf.set_x(pdf.l_margin)
        safe_line = line.encode("latin-1", errors="replace").decode("latin-1")
        if safe_line.strip():
            pdf.multi_cell(pdf.epw, 5.5, safe_line)
        else:
            pdf.ln(3)
    pdf.output(str(path))


def write_docx(path: Path, text: str) -> None:
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    doc.save(str(path))


def write_txt(path: Path, text: str) -> None:
    path.write_text(text.strip() + "\n", encoding="utf-8")


def generate_training_csv(output_path: Path = TRAINING_DATA_PATH) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "category", "text"])
        writer.writeheader()
        idx = 1
        for category, samples in TRAINING_TEMPLATES.items():
            for sample_text in samples:
                writer.writerow({"id": idx, "category": category, "text": sample_text})
                idx += 1
    return output_path


def generate_sample_resumes(output_dir: Path = SAMPLE_RESUMES_DIR) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for item in SAMPLE_RESUMES:
        target = output_dir / item["filename"]
        fmt = item["format"]
        if fmt == "pdf":
            write_pdf(target, item["content"])
        elif fmt == "docx":
            write_docx(target, item["content"])
        else:
            write_txt(target, item["content"])
        created.append(target)
    return created


if __name__ == "__main__":
    csv_path = generate_training_csv()
    files = generate_sample_resumes()
    print(f"Generated training dataset: {csv_path}")
    print(f"Generated {len(files)} sample resumes in: {SAMPLE_RESUMES_DIR}")
