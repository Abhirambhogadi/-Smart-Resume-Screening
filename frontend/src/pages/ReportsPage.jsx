import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import AuthChartImage from "../components/AuthChartImage";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import { useWorkspace } from "../context/WorkspaceContext";

export default function ReportsPage() {
  const navigate = useNavigate();
  const { bundle, maskPii, chartVersion, showToast } = useWorkspace();
  const [report, setReport] = useState(null);
  const [exporting, setExporting] = useState(false);

  const loadReport = async () => {
    try {
      const data = await api.getReport();
      setReport(data);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  useEffect(() => {
    loadReport();
  }, [bundle]);

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      await api.downloadRankingCsv(!maskPii);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setExporting(false);
    }
  };

  const s = report?.summary || {};
  const clf = report?.classification_evaluation;
  const cluster = report?.clustering;

  return (
    <>
      <PageBanner
        title="Recruitment Reports & ML Analytics"
        subtitle="Executive recruitment metrics, Logistic Regression evaluation, K-Means clustering visualizations, and exportable candidate reports."
      />

      <div className="kpi-grid kpi-grid-6">
        <KpiCard label="Total Resumes" value={String(s.total_resumes ?? 0)} />
        <KpiCard label="Total Jobs" value={String(s.total_jobs ?? 0)} />
        <KpiCard label="Eligible" value={String(s.eligible_count ?? 0)} />
        <KpiCard label="Needs Review" value={String(s.manual_review_count ?? 0)} />
        <KpiCard label="Shortlisted" value={String(s.shortlisted_count ?? 0)} />
        <KpiCard
          label="Avg Job Match"
          value={`${Number(s.average_match_pct ?? 0).toFixed(1)}%`}
        />
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3>Export &amp; Deep-Dive ML Modules</h3>
          <div className="btn-row" style={{ marginTop: 0 }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={!bundle || exporting}
              onClick={handleExportCsv}
            >
              {exporting ? "Exporting CSV..." : "Download Full Ranking CSV"}
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/classification")}
            >
              Classification Metrics
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/clustering")}
            >
              K-Means Clustering
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/analysis")}
            >
              NLP Text Inspection
            </button>
          </div>
        </div>
        {clf ? (
          <p className="muted-caption">
            <strong>Logistic Regression Classifier:</strong> {clf.cv_folds}-fold CV Accuracy{" "}
            <strong>{clf.cv_accuracy_mean.toFixed(2)}%</strong> | Weighted F1{" "}
            <strong>{clf.cv_f1_weighted.toFixed(2)}%</strong> |{" "}
            <strong>K-Means Clusters:</strong> {cluster?.effective_k ?? "—"} (Silhouette:{" "}
            {cluster?.silhouette_score !== null && cluster?.silhouette_score !== undefined
              ? cluster.silhouette_score.toFixed(3)
              : "N/A"}
            )
          </p>
        ) : (
          <p className="muted-caption">
            Run screening on uploaded resumes to populate classification, clustering, and ranking charts.
          </p>
        )}
      </div>

      {bundle ? (
        <>
          <div className="grid-2">
            <div className="card">
              <h3>Similarity vs Skill Match</h3>
              <AuthChartImage
                chartType="ranking"
                version={chartVersion}
                alt="Ranking comparison"
              />
            </div>
            <div className="card">
              <h3>Eligibility Distribution</h3>
              <AuthChartImage
                chartType="eligibility"
                version={chartVersion}
                alt="Eligibility distribution"
              />
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3>Predicted Job Category Distribution</h3>
              <AuthChartImage
                chartType="categories"
                version={chartVersion}
                alt="Category distribution"
              />
            </div>
            <div className="card">
              <h3>K-Means Candidate Clusters (PCA 2D)</h3>
              <AuthChartImage
                chartType="clusters"
                version={chartVersion}
                alt="K-Means clusters"
              />
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3>Skill Coverage Heatmap</h3>
              <AuthChartImage
                chartType="skill_gap"
                version={chartVersion}
                alt="Skill coverage heatmap"
              />
            </div>
            <div className="card">
              <h3>Classifier Confusion Matrix</h3>
              <AuthChartImage
                chartType="confusion_matrix"
                version={chartVersion}
                alt="Confusion matrix"
              />
            </div>
          </div>
        </>
      ) : null}
    </>
  );
}
