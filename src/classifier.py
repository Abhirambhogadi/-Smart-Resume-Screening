"""Module 6: Machine Learning Classification using Logistic Regression and Cross-Validation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline

from src.config import TRAINING_DATA_PATH
from src.preprocessor import TextPreprocessor


@dataclass
class ClassificationEvaluation:
    """Actual empirical evaluation metrics obtained from the training dataset."""

    dataset_size: int
    num_classes: int
    classes: list[str]
    cv_folds: int
    cv_accuracy_mean: float
    cv_accuracy_std: float
    cv_precision_weighted: float
    cv_recall_weighted: float
    cv_f1_weighted: float
    holdout_accuracy: float
    holdout_precision_weighted: float
    holdout_recall_weighted: float
    holdout_f1_weighted: float
    confusion_matrix: list[list[int]]
    per_class_report: dict[str, dict[str, float]]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ResumeClassificationPrediction:
    """Predicted job category and class probabilities for a single resume."""

    resume_id: str
    candidate_name: str
    predicted_category: str
    confidence_pct: float
    class_probabilities: dict[str, float] = field(default_factory=dict)


class ResumeCategoryClassifier:
    """TF-IDF + Logistic Regression classifier with Stratified K-Fold evaluation."""

    def __init__(
        self,
        dataset_path: Path | str = TRAINING_DATA_PATH,
        preprocessor: TextPreprocessor | None = None,
    ) -> None:
        self.dataset_path = Path(dataset_path)
        self.preprocessor = preprocessor or TextPreprocessor()
        self.pipeline: Pipeline | None = None
        self.evaluation: ClassificationEvaluation | None = None
        self.class_distribution: dict[str, int] = {}

    def load_training_data(self) -> pd.DataFrame:
        if not self.dataset_path.exists():
            raise FileNotFoundError(f"Training dataset not found: {self.dataset_path}")
        df = pd.read_csv(self.dataset_path)
        if not {"text", "category"}.issubset(df.columns):
            raise ValueError("Training CSV must contain 'text' and 'category' columns.")
        df = df.dropna(subset=["text", "category"]).copy()
        df["cleaned_text"] = df["text"].astype(str).apply(
            lambda t: self.preprocessor.preprocess(t).processed_text
        )
        return df

    @staticmethod
    def _build_pipeline() -> Pipeline:
        return Pipeline(
            steps=[
                (
                    "tfidf",
                    TfidfVectorizer(
                        stop_words="english",
                        ngram_range=(1, 2),
                        max_features=2000,
                        sublinear_tf=True,
                    ),
                ),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000,
                        random_state=42,
                    ),
                ),
            ]
        )

    def train_and_evaluate(self, cv_folds: int = 5) -> ClassificationEvaluation:
        """Fit Logistic Regression and compute real cross-validation and holdout metrics."""
        df = self.load_training_data()
        X = df["cleaned_text"].tolist()
        y = df["category"].astype(str).tolist()

        counts = df["category"].value_counts()
        self.class_distribution = {str(k): int(v) for k, v in counts.items()}
        classes = sorted(self.class_distribution.keys())

        min_class_count = int(counts.min())
        effective_folds = max(2, min(cv_folds, min_class_count))

        skf = StratifiedKFold(n_splits=effective_folds, shuffle=True, random_state=42)
        cv_scores = cross_validate(
            self._build_pipeline(),
            X,
            y,
            cv=skf,
            scoring=["accuracy", "precision_weighted", "recall_weighted", "f1_weighted"],
            return_train_score=False,
        )

        # Stratified holdout split for confusion matrix & per-class metrics
        test_size = 0.25 if len(X) >= 24 else 0.2
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, stratify=y, random_state=42
        )
        eval_pipe = self._build_pipeline()
        eval_pipe.fit(X_train, y_train)
        y_pred = eval_pipe.predict(X_test)

        cm = confusion_matrix(y_test, y_pred, labels=classes)
        report = classification_report(
            y_test, y_pred, labels=classes, output_dict=True, zero_division=0
        )

        # Fit final production model on all labeled training samples
        self.pipeline = self._build_pipeline()
        self.pipeline.fit(X, y)

        self.evaluation = ClassificationEvaluation(
            dataset_size=len(df),
            num_classes=len(classes),
            classes=classes,
            cv_folds=effective_folds,
            cv_accuracy_mean=round(float(np.mean(cv_scores["test_accuracy"])) * 100.0, 2),
            cv_accuracy_std=round(float(np.std(cv_scores["test_accuracy"])) * 100.0, 2),
            cv_precision_weighted=round(float(np.mean(cv_scores["test_precision_weighted"])) * 100.0, 2),
            cv_recall_weighted=round(float(np.mean(cv_scores["test_recall_weighted"])) * 100.0, 2),
            cv_f1_weighted=round(float(np.mean(cv_scores["test_f1_weighted"])) * 100.0, 2),
            holdout_accuracy=round(float(accuracy_score(y_test, y_pred)) * 100.0, 2),
            holdout_precision_weighted=round(
                float(precision_score(y_test, y_pred, average="weighted", zero_division=0)) * 100.0, 2
            ),
            holdout_recall_weighted=round(
                float(recall_score(y_test, y_pred, average="weighted", zero_division=0)) * 100.0, 2
            ),
            holdout_f1_weighted=round(
                float(f1_score(y_test, y_pred, average="weighted", zero_division=0)) * 100.0, 2
            ),
            confusion_matrix=cm.tolist(),
            per_class_report={
                k: {
                    metric: round(float(val), 4)
                    for metric, val in metrics.items()
                }
                for k, metrics in report.items()
                if isinstance(metrics, dict)
            },
        )
        return self.evaluation

    def predict_resumes(
        self,
        resumes: list[tuple[str, str, str]],
    ) -> list[ResumeClassificationPrediction]:
        """
        Predict categories for resumes.
        resumes: list of (resume_id, candidate_name, processed_text)
        """
        if self.pipeline is None:
            self.train_and_evaluate()

        assert self.pipeline is not None
        if not resumes:
            return []

        texts = [item[2] for item in resumes]
        preds = self.pipeline.predict(texts)
        probs = self.pipeline.predict_proba(texts)
        classes = [str(c) for c in self.pipeline.classes_]

        results: list[ResumeClassificationPrediction] = []
        for idx, (resume_id, candidate_name, _) in enumerate(resumes):
            prob_map = {
                classes[c_idx]: round(float(probs[idx][c_idx]) * 100.0, 2)
                for c_idx in range(len(classes))
            }
            pred_label = str(preds[idx])
            results.append(
                ResumeClassificationPrediction(
                    resume_id=resume_id,
                    candidate_name=candidate_name,
                    predicted_category=pred_label,
                    confidence_pct=prob_map.get(pred_label, 0.0),
                    class_probabilities=dict(
                        sorted(prob_map.items(), key=lambda kv: -kv[1])
                    ),
                )
            )
        return results
