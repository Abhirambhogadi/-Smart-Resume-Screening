"""Tests for Module 3: NLP Text Preprocessing."""

from __future__ import annotations

from src.preprocessor import TextPreprocessor


def test_text_preprocessing_pipeline() -> None:
    prep = TextPreprocessor(prefer_spacy=False)
    sample = (
        "Experienced Python & Scikit-learn Developer! Built TF-IDF pipelines, "
        "contact me at dev@example.com or https://github.com/user in 2024."
    )
    result = prep.preprocess(sample)

    assert result.lowercased_text == sample.lower()
    assert "dev@example.com" not in result.cleaned_text
    assert "https://github.com" not in result.cleaned_text
    assert "tfidf" in result.lemmatized_tokens
    assert "scikitlearn" in result.lemmatized_tokens
    assert "the" not in result.filtered_tokens
    assert "in" not in result.filtered_tokens
    assert len(result.processed_text) > 0


def test_empty_text_preprocessing() -> None:
    prep = TextPreprocessor()
    result = prep.preprocess("")
    assert result.tokens == []
    assert result.processed_text == ""
