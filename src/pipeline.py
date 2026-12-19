"""End-to-End 5-Layer Screening Pipeline Orchestrator aligned with the Internship Report."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from src.classifier import (
    ClassificationEvaluation,
    ResumeCategoryClassifier,
    ResumeClassificationPrediction,
)
from src.clusterer import ClusteringResult, cluster_resumes
from src.feature_extractor import TfidfFeaturesResult, extract_tfidf_features
from src.jd_manager import JobDescription, parse_job_description
from src.matcher import CandidateMatchResult, rank_candidates
from src.parser import ParsedResume
from src.preprocessor import PreprocessingResult, TextPreprocessor


@dataclass
class ScreeningBundle:
    """Complete output from running all 5 layers of the Smart Resume Screening pipeline."""

    job_description: JobDescription
    resumes: list[ParsedResume]
    jd_preprocessing: PreprocessingResult
    resume_preprocessings: dict[str, PreprocessingResult]
    tfidf_features: TfidfFeaturesResult
    ranked_matches: list[CandidateMatchResult]
    classifications: dict[str, ResumeClassificationPrediction]
    classification_evaluation: ClassificationEvaluation
    clustering: ClusteringResult
    class_distribution_training: dict[str, int] = field(default_factory=dict)


def run_screening_pipeline(
    resumes: list[ParsedResume],
    jd_text: str,
    jd_title: str = "",
    custom_required_skills: list[str] | None = None,
    min_experience_override: float | None = None,
    n_clusters: int = 3,
    prefer_spacy: bool = False,
    existing_overrides: dict[str, dict] | None = None,
    classifier: ResumeCategoryClassifier | None = None,
    progress_callback: Callable[[int, str], None] | None = None,
    preferred_skills: list[str] | None = None,
    min_education: str = "",
    required_certifications: list[str] | None = None,
    company_name: str = "",
    job_location: str = "",
    employment_type: str = "Full-time",
    salary_range: str = "",
) -> ScreeningBundle:
    """
    Execute the layered report architecture:
      1. Input Layer: Parsed resumes + Job description
      2. Preprocessing Layer: Cleaning, tokenization, stopword removal, lemmatization
      3. Feature Layer: TF-IDF vectorization and skill extraction
      4. Model Layer: Cosine similarity, Logistic Regression classification, K-Means clustering
      5. Output Layer: Ranked candidates, eligibility checks, quality scores, and skill-gap analysis
    """
    if not resumes:
        raise ValueError("Please upload or load at least one resume before running screening.")

    def _notify(pct: int, message: str) -> None:
        if progress_callback is not None:
            progress_callback(pct, message)

    _notify(10, "Initializing NLP preprocessor...")
    preprocessor = TextPreprocessor(prefer_spacy=prefer_spacy)

    _notify(25, "Analyzing job description requirements...")
    jd = parse_job_description(
        raw_text=jd_text,
        job_title=jd_title,
        custom_required_skills=custom_required_skills,
        min_experience_override=min_experience_override,
        preprocessor=preprocessor,
        company_name=company_name,
        preferred_skills=preferred_skills,
        min_education=min_education,
        required_certifications=required_certifications,
        job_location=job_location,
        employment_type=employment_type,
        salary_range=salary_range,
    )

    _notify(40, "Running NLP text preprocessing on resumes and job description...")
    jd_prep = preprocessor.preprocess(jd.raw_text)
    resume_preps: dict[str, PreprocessingResult] = {}
    processed_resume_texts: list[str] = []
    for res in resumes:
        prep = preprocessor.preprocess(res.raw_text)
        resume_preps[res.resume_id] = prep
        processed_resume_texts.append(prep.processed_text or res.raw_text.lower())

    _notify(55, "Extracting TF-IDF feature vectors...")
    tfidf_res = extract_tfidf_features(
        jd_processed_text=jd_prep.processed_text or jd.raw_text.lower(),
        resumes_processed_texts=processed_resume_texts,
    )

    _notify(70, "Computing cosine similarity and skill-gap rankings...")
    ranked = rank_candidates(
        jd=jd,
        resumes=resumes,
        tfidf_matrix=tfidf_res.matrix,
        resume_top_terms=tfidf_res.resume_top_terms,
        existing_overrides=existing_overrides,
    )

    _notify(85, "Running Logistic Regression classification and cross-validation...")
    clf = classifier or ResumeCategoryClassifier(preprocessor=preprocessor)
    if clf.evaluation is None or clf.pipeline is None:
        evaluation = clf.train_and_evaluate(cv_folds=5)
    else:
        evaluation = clf.evaluation

    clf_preds = clf.predict_resumes(
        [
            (r.resume_id, r.candidate_name, resume_preps[r.resume_id].processed_text)
            for r in resumes
        ]
    )
    clf_map = {pred.resume_id: pred for pred in clf_preds}

    _notify(95, "Running K-Means resume clustering...")
    clustering = cluster_resumes(
        resume_ids=[r.resume_id for r in resumes],
        candidate_names=[r.candidate_name for r in resumes],
        tfidf_matrix=tfidf_res.matrix,
        feature_names=tfidf_res.feature_names,
        requested_k=n_clusters,
    )

    _notify(100, "Screening pipeline completed.")
    return ScreeningBundle(
        job_description=jd,
        resumes=resumes,
        jd_preprocessing=jd_prep,
        resume_preprocessings=resume_preps,
        tfidf_features=tfidf_res,
        ranked_matches=ranked,
        classifications=clf_map,
        classification_evaluation=evaluation,
        clustering=clustering,
        class_distribution_training=clf.class_distribution,
    )
