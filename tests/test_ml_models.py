"""Tests for Modules 6 & 7: Logistic Regression Classification and K-Means Clustering."""

from __future__ import annotations

from src.classifier import ResumeCategoryClassifier
from src.clusterer import cluster_resumes, create_cluster_figure
from src.feature_extractor import extract_tfidf_features
from src.preprocessor import TextPreprocessor


def test_logistic_regression_training_cv_and_prediction() -> None:
    clf = ResumeCategoryClassifier()
    eval_res = clf.train_and_evaluate(cv_folds=5)

    assert eval_res.dataset_size >= 60
    assert eval_res.num_classes == 6
    assert 0.0 <= eval_res.cv_accuracy_mean <= 100.0
    assert 0.0 <= eval_res.cv_precision_weighted <= 100.0
    assert 0.0 <= eval_res.cv_recall_weighted <= 100.0
    assert 0.0 <= eval_res.cv_f1_weighted <= 100.0
    assert len(eval_res.confusion_matrix) == eval_res.num_classes

    prep = TextPreprocessor()
    nlp_text = prep.preprocess(
        "NLP Engineer skilled in NLTK spaCy TF-IDF cosine similarity BERT Hugging Face Python"
    ).processed_text
    devops_text = prep.preprocess(
        "Cloud DevOps Engineer managing AWS Kubernetes Docker CI/CD Jenkins Terraform Linux"
    ).processed_text

    preds = clf.predict_resumes(
        [
            ("RES-1", "Candidate NLP", nlp_text),
            ("RES-2", "Candidate DevOps", devops_text),
        ]
    )
    assert len(preds) == 2
    assert preds[0].predicted_category == "NLP & AI Engineering"
    assert preds[1].predicted_category == "Cloud & DevOps Engineering"
    assert preds[0].confidence_pct > 25.0


def test_kmeans_clustering_and_figure() -> None:
    prep = TextPreprocessor()
    docs = [
        prep.preprocess("Python Scikit-learn NLTK TF-IDF NLP Machine Learning").processed_text,
        prep.preprocess("Python Pandas NumPy TensorFlow Machine Learning NLP").processed_text,
        prep.preprocess("React TypeScript JavaScript HTML CSS Node.js Express").processed_text,
        prep.preprocess("React Angular JavaScript CSS Frontend Web UI").processed_text,
    ]
    jd_proc = prep.preprocess("Python Machine Learning NLP Engineer").processed_text
    feats = extract_tfidf_features(jd_proc, docs)

    clustering = cluster_resumes(
        resume_ids=["R1", "R2", "R3", "R4"],
        candidate_names=["A", "B", "C", "D"],
        tfidf_matrix=feats.matrix,
        feature_names=feats.feature_names,
        requested_k=2,
    )
    assert clustering.effective_k == 2
    assert len(clustering.assignments) == 4
    assert len(clustering.summaries) == 2
    assert clustering.silhouette_score is not None

    fig = create_cluster_figure(clustering)
    assert fig is not None
