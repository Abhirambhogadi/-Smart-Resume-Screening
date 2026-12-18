import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import AuthChartImage from "../components/AuthChartImage";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import { useWorkspace } from "../context/WorkspaceContext";

export default function ClusteringPage() {
  const {
    resumes,
    bundle,
    setBundle,
    chartVersion,
    setChartVersion,
    showToast,
  } = useWorkspace();

  const nResumes = resumes.length;
  const maxK = Math.min(10, nResumes);
  const [requestedK, setRequestedK] = useState(3);
  const [updating, setUpdating] = useState(false);

  useEffect(() => {
    if (nResumes < 2) {
      setRequestedK(1);
    } else if (nResumes === 2) {
      setRequestedK(2);
    } else if (bundle?.clustering?.effective_k) {
      setRequestedK(Math.max(2, Math.min(bundle.clustering.effective_k, maxK)));
    }
  }, [nResumes, maxK, bundle?.clustering?.effective_k]);

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Resume Clustering (K-Means)"
          subtitle="Group similar candidate resumes into clusters based on TF-IDF feature vectors and visualize in 2D space."
        />
        <div className="card">
          <p className="muted-caption">
            Run the screening pipeline first to compute TF-IDF vectors and resume clusters.
          </p>
        </div>
      </>
    );
  }

  const clustering = bundle.clustering;

  const handleRecluster = async () => {
    if (nResumes < 2) return;
    setUpdating(true);
    try {
      const k = nResumes === 2 ? 2 : Math.max(2, Math.min(maxK, requestedK));
      const res = await api.recluster(k);
      setBundle((prev) =>
        prev ? { ...prev, clustering: res.clustering } : prev
      );
      setChartVersion(Date.now());
      showToast(`Updated K-Means clustering with K=${res.clustering.effective_k}.`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setUpdating(false);
    }
  };

  return (
    <>
      <PageBanner
        title="Resume Clustering (K-Means)"
        subtitle="Group similar candidate resumes into clusters based on TF-IDF feature vectors and visualize in 2D space."
      />

      <div className="grid-asymmetric">
        <div className="card">
          <h3>Clustering Controls</h3>
          {nResumes < 2 ? (
            <div className="alert alert-warning">
              At least 2 resumes are required for K-Means clustering. Please upload more
              resumes to enable multi-cluster grouping.
            </div>
          ) : nResumes === 2 ? (
            <div className="alert alert-info">
              Exactly 2 resumes uploaded — Number of Clusters (K) is automatically set to 2.
            </div>
          ) : (
            <div>
              <label className="field-label" htmlFor="k-slider">
                Number of Clusters (K): <strong>{requestedK}</strong> (min 2, max {maxK})
              </label>
              <input
                id="k-slider"
                type="range"
                min="2"
                max={maxK}
                step="1"
                value={requestedK}
                onChange={(e) => setRequestedK(Number(e.target.value))}
              />
            </div>
          )}

          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary btn-full"
              disabled={nResumes < 2 || updating}
              onClick={handleRecluster}
            >
              {updating ? "Updating Clusters..." : "Re-Run K-Means Clustering"}
            </button>
          </div>
        </div>

        <div className="card">
          <h3>Clustering Quality Summary</h3>
          <div className="kpi-grid kpi-grid-3">
            <KpiCard label="Effective K" value={String(clustering.effective_k)} />
            <KpiCard
              label="Silhouette Score"
              value={
                clustering.silhouette_score !== null &&
                clustering.silhouette_score !== undefined
                  ? clustering.silhouette_score.toFixed(4)
                  : "N/A"
              }
            />
            <KpiCard label="K-Means Inertia" value={clustering.inertia.toFixed(4)} />
          </div>
          {clustering.note ? (
            <div className="alert alert-info">{clustering.note}</div>
          ) : null}
        </div>
      </div>

      <div className="grid-asymmetric">
        <div className="card">
          <h3>Cluster Visualization (Matplotlib PCA)</h3>
          <AuthChartImage
            chartType="clusters"
            version={chartVersion}
            alt="K-Means resume clusters 2D scatter plot"
          />
        </div>

        <div className="card">
          <h3>Cluster Groups &amp; Top Keywords</h3>
          <div className="table-wrap" style={{ marginBottom: "1rem" }}>
            <table>
              <thead>
                <tr>
                  <th>Cluster</th>
                  <th>Candidates</th>
                  <th>Members</th>
                  <th>Top Keywords</th>
                </tr>
              </thead>
              <tbody>
                {clustering.summaries.map((s) => (
                  <tr key={s.cluster_id}>
                    <td>
                      <strong>{s.cluster_label}</strong>
                    </td>
                    <td>{s.size}</td>
                    <td>{s.members.join(", ")}</td>
                    <td>{s.top_keywords.join(", ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3>Candidate Assignments</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Cluster</th>
                  <th>PC1</th>
                  <th>PC2</th>
                </tr>
              </thead>
              <tbody>
                {clustering.assignments.map((a) => (
                  <tr key={a.resume_id}>
                    <td>{a.candidate_name}</td>
                    <td>{a.cluster_label}</td>
                    <td>{a.x_coord}</td>
                    <td>{a.y_coord}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
}
