import React from "react";
import { useNavigate } from "react-router-dom";
import AuthChartImage from "../components/AuthChartImage";
import EligibilityBadge from "../components/EligibilityBadge";
import FairnessBanner from "../components/FairnessBanner";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

export default function DashboardPage() {
  const navigate = useNavigate();
  const { resumes, jobs, bundle, chartVersion, loadSamplesAndScreen, loadingWorkspace } =
    useWorkspace();

  if (loadingWorkspace && !bundle && resumes.length === 0) {
    return (
      <div className="center-loader">
        <div className="spinner" />
        <p>Loading recruiter dashboard...</p>
      </div>
    );
  }

  const ranked = bundle?.ranked_matches || [];
  const eligibleCount = ranked.filter((r) => r.eligibility_status === "ELIGIBLE").length;
  const notEligibleCount = ranked.filter(
    (r) => r.eligibility_status === "NOT ELIGIBLE"
  ).length;
  const manualReviewCount = ranked.filter(
    (r) => r.eligibility_status === "NEEDS MANUAL REVIEW"
  ).length;
  const shortlistedCount = ranked.filter(
    (r) => r.human_review_status === "Shortlisted (Human Verified)"
  ).length;

  const summaryKpis = (
    <div className="kpi-grid kpi-grid-6">
      <KpiCard
        label="Total Resumes"
        value={String(resumes.length)}
        subtext="PDF / DOCX / TXT"
      />
      <KpiCard
        label="Total Jobs"
        value={String(jobs.length)}
        subtext="Saved job roles"
      />
      <KpiCard
        label="Eligible Candidates"
        value={String(eligibleCount)}
        subtext="Meets mandatory criteria"
      />
      <KpiCard
        label="Not Eligible Candidates"
        value={String(notEligibleCount)}
        subtext="Below threshold / missing reqs"
      />
      <KpiCard
        label="Needs Review"
        value={String(manualReviewCount)}
        subtext="Missing / unparsed info"
      />
      <KpiCard
        label="Shortlisted Candidates"
        value={String(shortlistedCount)}
        subtext="Recruiter-verified"
      />
    </div>
  );

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Recruiter Dashboard"
          subtitle="Smart Resume Screening System — AI-powered candidate scoring, eligibility checking, job matching, and ranking."
        />
        {summaryKpis}
        <div className="card">
          <h3>Get Started in One Click</h3>
          <p>
            Upload candidate resumes (PDF, DOCX, TXT) or load the 8 built-in sample resumes and
            select or create a job requirement to run the NLP + ML screening pipeline.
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
              Go to Resume Upload
            </button>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/jobs")}
            >
              Manage Job Requirements
            </button>
          </div>
        </div>
      </>
    );
  }

  const jdInfo = bundle.job_description;
  const activeJob = jobs.find((j) => j.is_active) || jobs[0];

  return (
    <>
      <PageBanner
        title="Recruiter Dashboard"
        subtitle="Real-time overview of resumes, saved job roles, candidate eligibility, skill coverage, and ML insights."
      />
      {summaryKpis}

      <FairnessBanner />

      <div className="grid-asymmetric">
        <div className="card">
          <h3>Active Job Requirement</h3>
          <p>
            <strong>Role:</strong> {jdInfo.job_title}
            {activeJob?.company_name ? ` — ${activeJob.company_name}` : ""}
          </p>
          {activeJob?.job_location ? (
            <p>
              <strong>Location / Type:</strong> {activeJob.job_location} &bull;{" "}
              {activeJob.employment_type || "Full-time"}
            </p>
          ) : null}
          <p>
            <strong>Min Experience:</strong>{" "}
            {jdInfo.min_experience_years > 0
              ? `${jdInfo.min_experience_years.toFixed(1)} years`
              : "Not specified"}{" "}
            &bull; <strong>Education:</strong> {jdInfo.min_education || "Any"}
          </p>
          <p>
            <strong>Required Skills ({jdInfo.required_skills.length}):</strong>
          </p>
          <SkillPills items={jdInfo.required_skills} variant="neutral" emptyText="None detected" />
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={() => navigate("/jobs")}
            >
              Switch / Edit Jobs
            </button>
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={() => navigate("/eligibility")}
            >
              Eligibility Details
            </button>
          </div>
        </div>

        <div className="card">
          <div className="card-header-row">
            <h3>Top Candidate Ranking Preview</h3>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => navigate("/ranking")}
            >
              Open Shortlisting Table
            </button>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Candidate</th>
                  <th>Match Score</th>
                  <th>Eligibility</th>
                  <th>Matched Skills</th>
                  <th>Decision</th>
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
                      <strong>{(r.job_match_score_pct ?? r.similarity_score_pct).toFixed(1)}%</strong>
                    </td>
                    <td>
                      <EligibilityBadge status={r.eligibility_status} />
                    </td>
                    <td>
                      {r.matched_skills.slice(0, 4).join(", ")}
                      {r.matched_skills.length > 4
                        ? ` (+${r.matched_skills.length - 4})`
                        : ""}
                    </td>
                    <td>{r.human_review_status}</td>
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
          <h3>Candidate Eligibility Breakdown</h3>
          <AuthChartImage
            chartType="eligibility"
            version={chartVersion}
            alt="Candidate eligibility breakdown chart"
          />
        </div>
      </div>
    </>
  );
}
