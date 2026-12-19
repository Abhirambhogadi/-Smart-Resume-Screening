import React from "react";
import AuthChartImage from "../components/AuthChartImage";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

export default function SkillGapAnalysisPage() {
  const { bundle, selectedCandidateId, setSelectedCandidateId, chartVersion } =
    useWorkspace();

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Skill Gap Analysis"
          subtitle="Compare matched skills, missing mandatory skills, missing preferred skills, additional candidate skills, and actionable improvement suggestions."
        />
        <div className="card">
          <p className="muted-caption">
            Run the screening pipeline first to generate skill-gap insights.
          </p>
        </div>
      </>
    );
  }

  const ranked = bundle.ranked_matches || [];
  const jd = bundle.job_description;
  const selectedMatch =
    ranked.find((r) => r.resume_id === selectedCandidateId) || ranked[0];
  const missingPref = selectedMatch.missing_preferred_skills || [];
  const suggestions = selectedMatch.skill_gap_suggestions || [];

  return (
    <>
      <PageBanner
        title="Skill Gap Analysis"
        subtitle="Compare mandatory vs preferred skill alignment, additional candidate capabilities, and profile improvement guidance."
      />

      <div className="card">
        <label className="field-label" htmlFor="skill-gap-cand">
          Select Candidate for Detailed Skill Gap Breakdown
        </label>
        <select
          id="skill-gap-cand"
          value={selectedMatch.resume_id}
          onChange={(e) => setSelectedCandidateId(e.target.value)}
        >
          {ranked.map((r) => (
            <option key={r.resume_id} value={r.resume_id}>
              #{r.rank} {r.candidate_name} ({r.skill_match_pct.toFixed(1)}% mandatory skills)
            </option>
          ))}
        </select>
      </div>

      <div className="kpi-grid kpi-grid-4">
        <KpiCard
          label="Mandatory Skills"
          value={String(jd.required_skills.length)}
        />
        <KpiCard
          label="Matched Skills"
          value={String(selectedMatch.matched_skills.length)}
        />
        <KpiCard
          label="Missing Mandatory"
          value={String(selectedMatch.missing_skills.length)}
        />
        <KpiCard
          label="Missing Preferred"
          value={String(missingPref.length)}
          subtext={`${selectedMatch.skill_match_pct.toFixed(1)}% mandatory match`}
        />
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>Matched Skills</h3>
          <SkillPills
            items={selectedMatch.matched_skills}
            variant="matched"
            emptyText="No required skills matched."
          />

          <h3 style={{ marginTop: "1rem" }}>Additional Candidate Skills</h3>
          <SkillPills
            items={selectedMatch.extra_skills}
            variant="neutral"
            emptyText="None beyond JD requirements."
          />
        </div>

        <div className="card">
          <h3>Missing Mandatory Skills</h3>
          <SkillPills
            items={selectedMatch.missing_skills}
            variant="missing"
            emptyText="Zero missing mandatory skills!"
          />

          <h3 style={{ marginTop: "1rem" }}>Missing Preferred Skills</h3>
          <SkillPills
            items={missingPref}
            variant="missing"
            emptyText="No missing preferred skills (or none specified)."
          />
        </div>
      </div>

      <div className="card">
        <h3>Profile Improvement Suggestions &amp; Context</h3>
        <p>
          <strong>Experience Comparison:</strong> {selectedMatch.experience_gap_note}
        </p>
        <p>
          <strong>Qualification Check:</strong> {selectedMatch.qualification_match_note}
        </p>
        {suggestions.length ? (
          <div className="alert alert-info" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            <strong>Recommended Next Steps for Candidate Profile:</strong>
            <ul className="styled-list" style={{ marginBottom: 0 }}>
              {suggestions.map((tip, idx) => (
                <li key={idx}>{tip}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>

      {jd.required_skills.length > 0 ? (
        <div className="card">
          <h3>Skill Coverage Matrix Across All Candidates</h3>
          <AuthChartImage
            chartType="skill_gap"
            version={chartVersion}
            alt="Skill gap coverage matrix"
          />
        </div>
      ) : null}

      <div className="card">
        <h3>All Candidates Skill Gap Summary</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Candidate</th>
                <th>Skill Match %</th>
                <th>Matched Skills</th>
                <th>Missing Mandatory</th>
                <th>Missing Preferred</th>
              </tr>
            </thead>
            <tbody>
              {ranked.map((r) => (
                <tr key={r.resume_id}>
                  <td>#{r.rank}</td>
                  <td>
                    <strong>{r.candidate_name}</strong>
                  </td>
                  <td>{r.skill_match_pct.toFixed(1)}%</td>
                  <td>{r.matched_skills.join(", ") || "None"}</td>
                  <td>{r.missing_skills.join(", ") || "None"}</td>
                  <td>{(r.missing_preferred_skills || []).join(", ") || "None"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
