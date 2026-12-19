import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import EligibilityBadge from "../components/EligibilityBadge";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import { useWorkspace } from "../context/WorkspaceContext";

export default function EligibilityCheckerPage() {
  const { resumes, jobs, activeJobId, showToast } = useWorkspace();
  const [selectedJobId, setSelectedJobId] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [loading, setLoading] = useState(false);
  const [report, setReport] = useState(null);

  useEffect(() => {
    if (!selectedJobId && activeJobId) {
      setSelectedJobId(String(activeJobId));
    } else if (!selectedJobId && jobs.length > 0) {
      setSelectedJobId(String(jobs[0].id));
    }
  }, [activeJobId, jobs, selectedJobId]);

  const effectiveJobId = selectedJobId || (activeJobId ? String(activeJobId) : jobs[0]?.id ? String(jobs[0].id) : "");

  const runCheck = async (jobId) => {
    if (!resumes.length || !jobId) return;
    setLoading(true);
    try {
      const data = await api.checkEligibility({ job_id: Number(jobId) });
      setReport(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (resumes.length > 0 && effectiveJobId) {
      runCheck(effectiveJobId);
    } else {
      setReport(null);
    }
  }, [resumes.length, effectiveJobId]);

  if (!resumes.length) {
    return (
      <>
        <PageBanner
          title="Candidate Job Eligibility Checker"
          subtitle="Verify mandatory education, experience, skills, and certifications without ever auto-rejecting candidates whose details are missing."
        />
        <div className="card">
          <p className="muted-caption">
            Upload candidate resumes first on the <strong>Resume Upload</strong> page.
          </p>
        </div>
      </>
    );
  }

  const evaluations = (report?.evaluations || []).filter(
    (ev) => statusFilter === "ALL" || ev.eligibility_status === statusFilter
  );
  const summary = report?.summary || {
    ELIGIBLE: 0,
    "NOT ELIGIBLE": 0,
    "NEEDS MANUAL REVIEW": 0,
  };

  return (
    <>
      <PageBanner
        title="Candidate Job Eligibility Checker"
        subtitle="Strict mandatory-criteria verification (ELIGIBLE / NOT ELIGIBLE / NEEDS MANUAL REVIEW) kept strictly separate from similarity scoring."
      />

      <div className="card">
        <div className="form-grid" style={{ alignItems: "end" }}>
          <div>
            <label className="field-label" htmlFor="elig-job-select">
              Evaluate Candidates Against Job Requirement
            </label>
            <select
              id="elig-job-select"
              value={effectiveJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
            >
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.job_title}
                  {j.company_name ? ` — ${j.company_name}` : ""}
                  {j.is_active ? " (Active)" : ""}
                </option>
              ))}
            </select>
          </div>
          <div className="btn-row" style={{ marginTop: 0 }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={loading || !effectiveJobId}
              onClick={() => runCheck(effectiveJobId)}
            >
              {loading ? "Checking Criteria..." : "Run Eligibility Check"}
            </button>
          </div>
        </div>
      </div>

      <div className="kpi-grid kpi-grid-3">
        <KpiCard
          label="ELIGIBLE"
          value={String(summary.ELIGIBLE || 0)}
          subtext="All mandatory requirements satisfied"
        />
        <KpiCard
          label="NEEDS MANUAL REVIEW"
          value={String(summary["NEEDS MANUAL REVIEW"] || 0)}
          subtext="Missing/unparsed details — never auto-rejected"
        />
        <KpiCard
          label="NOT ELIGIBLE"
          value={String(summary["NOT ELIGIBLE"] || 0)}
          subtext="Verified shortfall on mandatory criteria"
        />
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3>Candidate Eligibility Evaluations ({evaluations.length})</h3>
          <div className="chip-filter-row" style={{ marginTop: 0 }}>
            {["ALL", "ELIGIBLE", "NEEDS MANUAL REVIEW", "NOT ELIGIBLE"].map((st) => (
              <button
                key={st}
                type="button"
                className={`filter-chip ${statusFilter === st ? "active" : ""}`}
                onClick={() => setStatusFilter(st)}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {evaluations.map((ev) => (
          <div key={ev.resume_id} className="job-card-item">
            <div className="card-header-row" style={{ marginBottom: "0.45rem" }}>
              <div>
                <strong>{ev.candidate_name}</strong>{" "}
                <span className="muted-caption">
                  ({ev.filename} &bull; {Number(ev.experience_years || 0).toFixed(1)} yrs exp)
                </span>
              </div>
              <EligibilityBadge status={ev.eligibility_status} />
            </div>

            <p style={{ margin: "0.35rem 0" }}>
              <strong>Decision Reason:</strong> {ev.reasons.join(" ")}
            </p>

            <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
              <table>
                <thead>
                  <tr>
                    <th>Criterion</th>
                    <th>Job Requirement</th>
                    <th>Extracted Candidate Value</th>
                    <th>Result</th>
                    <th>Explanation</th>
                  </tr>
                </thead>
                <tbody>
                  {ev.checks.map((chk) => (
                    <tr key={chk.criterion}>
                      <td>
                        <strong>{chk.criterion}</strong>
                      </td>
                      <td>{chk.requirement}</td>
                      <td>{chk.candidate_value}</td>
                      <td>{chk.outcome}</td>
                      <td>{chk.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
