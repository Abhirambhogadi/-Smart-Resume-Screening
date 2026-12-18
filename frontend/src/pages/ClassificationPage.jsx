import React, { useState } from "react";
import { api } from "../api/client";
import AuthChartImage from "../components/AuthChartImage";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import { useWorkspace } from "../context/WorkspaceContext";

export default function ClassificationPage() {
  const {
    bundle,
    setBundle,
    chartVersion,
    setChartVersion,
    showToast,
  } = useWorkspace();
  const [cvFolds, setCvFolds] = useState(
    bundle?.classification_evaluation?.cv_folds || 5
  );
  const [evaluating, setEvaluating] = useState(false);

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Resume Classification (Logistic Regression)"
          subtitle="Categorize uploaded resumes into job domains and inspect actual cross-validation metrics."
        />
        <div className="card">
          <p className="muted-caption">
            Upload resumes and run the screening pipeline to view predicted categories and evaluation metrics.
          </p>
        </div>
      </>
    );
  }

  const ev = bundle.classification_evaluation;
  const predictions = bundle.ranked_matches
    .map((m) => ({
      rank: m.rank,
      pred: bundle.classifications?.[m.resume_id],
    }))
    .filter((item) => item.pred);

  const handleEvaluate = async () => {
    setEvaluating(true);
    try {
      const folds = Math.max(2, Math.min(6, Number(cvFolds) || 5));
      const res = await api.evaluateClassifier(folds);
      setBundle((prev) =>
        prev
          ? { ...prev, classification_evaluation: res.classification_evaluation }
          : prev
      );
      setChartVersion(Date.now());
      showToast(
        `Evaluated Logistic Regression with ${res.classification_evaluation.cv_folds}-fold Stratified Cross-Validation.`
      );
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <>
      <PageBanner
        title="Resume Classification (Logistic Regression)"
        subtitle="Categorize uploaded resumes into job domains and inspect actual cross-validation metrics."
      />

      <div className="card">
        <div className="form-grid" style={{ alignItems: "end" }}>
          <div>
            <label className="field-label" htmlFor="cv-folds-slider">
              Stratified K-Fold Splits: <strong>{cvFolds}</strong>
            </label>
            <input
              id="cv-folds-slider"
              type="range"
              min="2"
              max="6"
              step="1"
              value={cvFolds}
              onChange={(e) => setCvFolds(Number(e.target.value))}
            />
          </div>
          <div>
            <button
              type="button"
              className="btn btn-primary btn-full"
              disabled={evaluating}
              onClick={handleEvaluate}
            >
              {evaluating
                ? "Evaluating Model..."
                : "Train & Re-Evaluate Logistic Regression"}
            </button>
          </div>
        </div>
      </div>

      <div className="kpi-grid kpi-grid-4">
        <KpiCard
          label="CV Accuracy"
          value={`${ev.cv_accuracy_mean.toFixed(2)}%`}
          subtext={`±${ev.cv_accuracy_std.toFixed(2)}% (${ev.cv_folds}-fold)`}
        />
        <KpiCard
          label="CV Precision"
          value={`${ev.cv_precision_weighted.toFixed(2)}%`}
          subtext="Weighted"
        />
        <KpiCard
          label="CV Recall"
          value={`${ev.cv_recall_weighted.toFixed(2)}%`}
          subtext="Weighted"
        />
        <KpiCard
          label="CV F1-Score"
          value={`${ev.cv_f1_weighted.toFixed(2)}%`}
          subtext={`n=${ev.dataset_size} samples`}
        />
      </div>

      <p className="muted-caption" style={{ marginBottom: "1rem" }}>
        Holdout Split Metrics — Accuracy: {ev.holdout_accuracy.toFixed(2)}% | Precision:{" "}
        {ev.holdout_precision_weighted.toFixed(2)}% | Recall:{" "}
        {ev.holdout_recall_weighted.toFixed(2)}% | F1-Score:{" "}
        {ev.holdout_f1_weighted.toFixed(2)}%
      </p>

      <div className="card">
        <h3>Predicted Job Categories for Uploaded Resumes</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Candidate</th>
                <th>Predicted Job Category</th>
                <th>Confidence</th>
                <th>Top 3 Class Probabilities</th>
              </tr>
            </thead>
            <tbody>
              {predictions.map(({ rank, pred }) => {
                const top3 = Object.entries(pred.class_probabilities || {})
                  .slice(0, 3)
                  .map(([cat, prob]) => `${cat}: ${prob.toFixed(1)}%`)
                  .join(" | ");
                return (
                  <tr key={pred.resume_id}>
                    <td>#{rank}</td>
                    <td>
                      <strong>{pred.candidate_name}</strong>
                    </td>
                    <td>{pred.predicted_category}</td>
                    <td>{pred.confidence_pct.toFixed(2)}%</td>
                    <td>{top3}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>Holdout Confusion Matrix</h3>
          <AuthChartImage
            chartType="confusion_matrix"
            version={chartVersion}
            alt="Logistic regression confusion matrix"
          />
        </div>

        <div className="card">
          <h3>Per-Class Classification Report</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Category</th>
                  <th>Precision</th>
                  <th>Recall</th>
                  <th>F1-Score</th>
                  <th>Support</th>
                </tr>
              </thead>
              <tbody>
                {ev.classes.map((cls) => {
                  const st = ev.per_class_report[cls] || {};
                  return (
                    <tr key={cls}>
                      <td>{cls}</td>
                      <td>{((st.precision || 0) * 100).toFixed(1)}%</td>
                      <td>{((st.recall || 0) * 100).toFixed(1)}%</td>
                      <td>{((st["f1-score"] || 0) * 100).toFixed(1)}%</td>
                      <td>{Math.round(st.support || 0)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
}
