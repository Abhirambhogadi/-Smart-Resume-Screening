import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import EligibilityBadge from "../components/EligibilityBadge";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

export default function JobRecommendationsPage() {
  const { resumes, jobs, selectedResumeId, setSelectedResumeId, showToast } =
    useWorkspace();
  const [loading, setLoading] = useState(false);
  const [recData, setRecData] = useState(null);

  const effectiveResumeId = selectedResumeId || (resumes[0]?.resume_id ?? "");

  const fetchRecommendations = async (resumeId) => {
    if (!resumeId || !jobs.length) return;
    setLoading(true);
    try {
      const data = await api.getJobRecommendations({ resume_id: resumeId, top_n: 5 });
      setRecData(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (effectiveResumeId && jobs.length > 0) {
      fetchRecommendations(effectiveResumeId);
    } else {
      setRecData(null);
    }
  }, [effectiveResumeId, jobs.length]);

  if (!resumes.length) {
    return (
      <>
        <PageBanner
          title="AI Best-Fit Job Recommendations"
          subtitle="Compare a candidate's skills, education, experience, projects, and certifications against all saved job descriptions to find top 5 suitable roles."
        />
        <div className="card">
          <p className="muted-caption">
            Upload at least one resume on the <strong>Resume Upload</strong> page to generate job recommendations.
          </p>
        </div>
      </>
    );
  }

  return (
    <>
      <PageBanner
        title="AI Best-Fit Job Recommendations"
        subtitle="Ranks the top 5 suitable roles across all stored recruiter jobs using TF-IDF similarity, skill alignment, experience, projects, certifications, and eligibility."
      />

      <div className="card">
        <div className="form-grid" style={{ alignItems: "end" }}>
          <div>
            <label className="field-label" htmlFor="rec-resume-select">
              Select Candidate Resume
            </label>
            <select
              id="rec-resume-select"
              value={effectiveResumeId}
              onChange={(e) => setSelectedResumeId(e.target.value)}
            >
              {resumes.map((r) => (
                <option key={r.resume_id} value={r.resume_id}>
                  {r.candidate_name} ({r.filename})
                </option>
              ))}
            </select>
          </div>
          <div className="btn-row" style={{ marginTop: 0 }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={loading || !effectiveResumeId}
              onClick={() => fetchRecommendations(effectiveResumeId)}
            >
              {loading ? "Matching Jobs..." : `Refresh Top 5 Jobs (${jobs.length} Stored)`}
            </button>
          </div>
        </div>
      </div>

      {recData?.recommendations?.length ? (
        recData.recommendations.map((rec) => (
          <div key={rec.job_id ?? rec.job_title} className="card">
            <div className="card-header-row">
              <div>
                <h3>
                  #{rec.rank} {rec.job_title}
                </h3>
                <p className="muted-caption">
                  {rec.company_name} &bull; {rec.job_location} &bull; {rec.employment_type}
                </p>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
                <span className="badge badge-neutral">
                  Match: <strong>{rec.matching_percentage.toFixed(1)}%</strong>
                </span>
                <EligibilityBadge status={rec.eligibility_status} />
              </div>
            </div>

            <p>{rec.explanation}</p>

            <div className="grid-2" style={{ marginBottom: 0 }}>
              <div>
                <p>
                  <strong>Matched Skills ({rec.matched_skills.length}):</strong>
                </p>
                <SkillPills
                  items={rec.matched_skills}
                  variant="matched"
                  emptyText="No direct skill matches"
                />
              </div>
              <div>
                <p>
                  <strong>Missing Mandatory Skills ({rec.missing_skills.length}):</strong>
                </p>
                <SkillPills
                  items={rec.missing_skills}
                  variant="missing"
                  emptyText="Zero missing required skills"
                />
              </div>
            </div>
          </div>
        ))
      ) : (
        <div className="card">
          <p className="muted-caption">
            {loading ? "Evaluating candidate across saved jobs..." : "No saved jobs available."}
          </p>
        </div>
      )}
    </>
  );
}
