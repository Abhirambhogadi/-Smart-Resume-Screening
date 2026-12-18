import React from "react";
import { useNavigate } from "react-router-dom";
import AuthChartImage from "../components/AuthChartImage";
import FairnessBanner from "../components/FairnessBanner";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

export default function DashboardPage() {
  const navigate = useNavigate();
  const { resumes, bundle, chartVersion, loadSamplesAndScreen, loadingWorkspace } =
    useWorkspace();

  if (loadingWorkspace && !bundle && resumes.length === 0) {
    return (
      <div className="center-loader">
        <div className="spinner" />
        <p>Loading recruiter dashboard...</p>
      </div>
    );
  }

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Recruiter Dashboard"
          subtitle="Smart Resume Screening System Using NLP and Machine Learning — Real-time overview of candidates, skills, and model insights."
        />
        <div className="kpi-grid">
          <KpiCard label="Resumes Uploaded" value={String(resumes.length)} subtext="Ready in workspace" />
          <KpiCard label="Candidates Analyzed" value="0" subtext="Run screening to compute" />
          <KpiCard label="Average Match" value="0.0%" subtext="Cosine similarity" />
          <KpiCard label="Shortlisted" value="0" subtext="Human-verified / Strong Fit" />
          <KpiCard label="Top Candidate" value="—" subtext="Pending analysis" />
        </div>
        <div className="card">
          <h3>Get Started in One Click</h3>
          <p>
            Upload candidate resumes (PDF, DOCX, TXT) or load the 8 built-in sample resumes and
            configure a job description to run the 5-layer NLP + ML screening pipeline.
          </p>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              onClick={loadSamplesAndScreen}
            >
              Load Sample Data &amp; Screen Now
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/upload")}
            >
              Go to Upload Resumes
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/jd")}
            >
              Configure Job Description
            </button>
          </div>
        </div>
      </>
    );
  }

  const ranked = bundle.ranked_matches || [];
  const avgSim = ranked.length
    ? (ranked.reduce((acc, r) => acc + r.similarity_score_pct, 0) / ranked.length).toFixed(1)
    : "0.0";
  const shortlisted = ranked.filter(
    (r) =>
      r.human_review_status === "Shortlisted (Human Verified)" ||
      (r.human_review_status === "Pending Review" && r.combined_match_pct >= 55)
  ).length;
  const top = ranked[0];
  const jdInfo = bundle.job_description;

  return (
    <>
      <PageBanner
        title="Recruiter Dashboard"
        subtitle="Real-time overview of candidates, skill coverage, and ML insights."
      />
      <div className="kpi-grid">
        <KpiCard label="Total Resumes Uploaded" value={String(resumes.length)} subtext="PDF / DOCX / TXT" />
        <KpiCard label="Candidates Analyzed" value={String(ranked.length)} subtext="5-layer NLP + ML pipeline" />
        <KpiCard label="Average Matching %" value={`${avgSim}%`} subtext="TF-IDF Cosine Similarity" />
        <KpiCard label="Shortlisted / Priority" value={String(shortlisted)} subtext="Incl. human-verified" />
        <KpiCard
          label="Top-Ranked Candidate"
          value={top ? top.candidate_name : "—"}
          subtext={top ? `${top.similarity_score_pct.toFixed(1)}% similarity` : ""}
        />
      </div>

      <FairnessBanner />

      <div className="grid-asymmetric">
        <div className="card">
          <h3>Active Job Description</h3>
          <p>
            <strong>Role:</strong> {jdInfo.job_title}
          </p>
          <p>
            <strong>Min Experience:</strong>{" "}
            {jdInfo.min_experience_years > 0
              ? `${jdInfo.min_experience_years.toFixed(1)} years`
              : "Not specified"}
          </p>
          <p>
            <strong>Required Skills ({jdInfo.required_skills.length}):</strong>
          </p>
          <SkillPills items={jdInfo.required_skills} variant="neutral" emptyText="None detected" />
          {jdInfo.qualifications?.length ? (
            <>
              <p>
                <strong>Qualifications:</strong>
              </p>
              {jdInfo.qualifications.slice(0, 3).map((q, i) => (
                <p key={i} className="bullet-line">
                  &bull; {q}
                </p>
              ))}
            </>
          ) : null}
        </div>

        <div className="card">
          <h3>Top Candidate Ranking Table</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Candidate</th>
                  <th>Skills Match</th>
                  <th>Similarity Score</th>
                  <th>Skill Match %</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {ranked.map((r) => (
                  <tr key={r.resume_id}>
                    <td>
                      <strong>#{r.rank}</strong>
                    </td>
                    <td>{r.candidate_name}</td>
                    <td>
                      {r.matched_skills.slice(0, 4).join(", ")}
                      {r.matched_skills.length > 4
                        ? ` (+${r.matched_skills.length - 4})`
                        : ""}
                    </td>
                    <td>
                      <strong>{r.similarity_score_pct.toFixed(2)}%</strong>
                    </td>
                    <td>{r.skill_match_pct.toFixed(1)}%</td>
                    <td>
                      {r.human_review_status !== "Pending Review"
                        ? r.human_review_status
                        : r.ai_advisory_label}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>Candidate Similarity vs Skill Match</h3>
          <AuthChartImage
            chartType="ranking"
            version={chartVersion}
            alt="Candidate similarity vs skill match chart"
          />
        </div>
        <div className="card">
          <h3>Predicted Resume Category Distribution</h3>
          <AuthChartImage
            chartType="categories"
            version={chartVersion}
            alt="Predicted resume category distribution"
          />
        </div>
      </div>
    </>
  );
}
