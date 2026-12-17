"""Module 4: TF-IDF Feature Extraction and Keyword Weighting."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer


@dataclass
class TfidfFeaturesResult:
    """Numerical TF-IDF matrix and vocabulary metadata for JD + Resumes."""

    vectorizer: TfidfVectorizer
    matrix: object  # scipy sparse matrix (n_docs x n_features)
    feature_names: np.ndarray
    jd_top_terms: list[tuple[str, float]]
    resume_top_terms: list[list[tuple[str, float]]]


def extract_tfidf_features(
    jd_processed_text: str,
    resumes_processed_texts: list[str],
    max_features: int = 1500,
    ngram_range: tuple[int, int] = (1, 2),
) -> TfidfFeaturesResult:
    """
    Build TF-IDF matrix following the report methodology:
    docs = [job_description] + resume_texts
    vectors = tfidf.fit_transform(docs)
    """
    if not jd_processed_text.strip():
        raise ValueError("Processed job description text cannot be empty.")
    if not resumes_processed_texts:
        raise ValueError("At least one processed resume text is required.")

    docs = [jd_processed_text] + resumes_processed_texts
    vectorizer = TfidfVectorizer(
        stop_words="english",
        max_features=max_features,
        ngram_range=ngram_range,
        sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform(docs)
    feature_names = vectorizer.get_feature_names_out()

    def _top_terms_for_row(row_idx: int, top_k: int = 10) -> list[tuple[str, float]]:
        row = matrix[row_idx].toarray().ravel()
        if row.size == 0:
            return []
        top_indices = np.argsort(row)[::-1][:top_k]
        return [
            (str(feature_names[idx]), round(float(row[idx]), 4))
            for idx in top_indices
            if row[idx] > 0
        ]

    jd_top_terms = _top_terms_for_row(0, top_k=12)
    resume_top_terms = [
        _top_terms_for_row(i + 1, top_k=10) for i in range(len(resumes_processed_texts))
    ]

    return TfidfFeaturesResult(
        vectorizer=vectorizer,
        matrix=matrix,
        feature_names=feature_names,
        jd_top_terms=jd_top_terms,
        resume_top_terms=resume_top_terms,
    )
