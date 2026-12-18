import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

export default function JobDescriptionPage() {
  const { jd, setJd, templates, resumes, runScreening, showToast } = useWorkspace();

  const [selectedTpl, setSelectedTpl] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [rawText, setRawText] = useState("");
  const [skillsInput, setSkillsInput] = useState("");
  const [minExp, setMinExp] = useState(1.0);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!jd) return;
    setJobTitle(jd.job_title || "");
    setRawText(jd.raw_text || "");
    setSkillsInput((jd.custom_skills || []).join(", "));
    setMinExp(jd.min_experience_years ?? 1.0);
  }, [jd]);

  const handleApplyTemplate = () => {
    const tpl = templates.find((t) => t.id === selectedTpl);
    if (!tpl) return;
    setRawText(tpl.raw_text);
    setJobTitle(tpl.name);
    setSkillsInput("");
    showToast(`Loaded template "${tpl.name}". Click Save & Analyze JD.`);
  };

  const handleSave = async (andRun = false) => {
    if (rawText.trim().length < 20) {
      showToast("Job description must contain at least 20 characters.", true);
      return;
    }
    setSaving(true);
    try {
      const customSkills = skillsInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.updateJd({
        job_title: jobTitle.trim(),
        raw_text: rawText,
        custom_required_skills: customSkills,
        min_experience_years: Number(minExp) || 0,
      });
      setJd(res.jd);
      showToast("Job description validated and analyzed.");
      if (andRun) {
        await runScreening(3);
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  const parsed = jd?.parsed_jd;

  return (
    <>
      <PageBanner
        title="Job Description Management"
        subtitle="Create, load, or customize the target job description, required skills, qualifications, and experience threshold."
      />

      <div className="grid-asymmetric">
        <div className="card">
          <h3>Job Description Editor</h3>
          <label className="field-label" htmlFor="jd-tpl">
            Load Sample Job Description Template
          </label>
          <div className="inline-row">
            <select
              id="jd-tpl"
              value={selectedTpl}
              onChange={(e) => setSelectedTpl(e.target.value)}
            >
              <option value="">-- Custom / Keep Current --</option>
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn-outline"
              disabled={!selectedTpl}
              onClick={handleApplyTemplate}
            >
              Apply Template
            </button>
          </div>

          <label className="field-label" htmlFor="jd-title-in">
            Job Title
          </label>
          <input
            id="jd-title-in"
            type="text"
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
          />

          <label className="field-label" htmlFor="jd-text-in">
            Job Description Text
          </label>
          <textarea
            id="jd-text-in"
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder="Paste full job description including responsibilities, required skills, qualifications, and experience..."
          />

          <label className="field-label" htmlFor="jd-skills-in">
            Required Skills (comma-separated, merged with auto-extracted skills)
          </label>
          <input
            id="jd-skills-in"
            type="text"
            value={skillsInput}
            onChange={(e) => setSkillsInput(e.target.value)}
            placeholder="e.g., python, scikit-learn, nlp, tf-idf, streamlit"
          />

          <label className="field-label" htmlFor="jd-exp-in">
            Minimum Required Experience (Years)
          </label>
          <input
            id="jd-exp-in"
            type="number"
            min="0"
            max="25"
            step="0.5"
            value={minExp}
            onChange={(e) => setMinExp(e.target.value)}
          />

          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={saving}
              onClick={() => handleSave(false)}
            >
              Save &amp; Analyze JD
            </button>
            <button
              type="button"
              className="btn btn-accent"
              disabled={saving || resumes.length === 0}
              onClick={() => handleSave(true)}
            >
              Save JD &amp; Run Screening
            </button>
          </div>
        </div>

        <div className="card">
          <h3>Extracted Job Requirements</h3>
          {parsed ? (
            <>
              <p>
                <strong>Role:</strong> {parsed.job_title}
              </p>
              <p>
                <strong>Experience Requirement:</strong>{" "}
                {parsed.min_experience_years.toFixed(1)} years
              </p>
              <p>
                <strong>
                  Extracted Required Skills ({parsed.required_skills.length}):
                </strong>
              </p>
              <SkillPills
                items={parsed.required_skills}
                variant="neutral"
                emptyText="No known skills detected."
              />
              <p>
                <strong>Detected Qualifications:</strong>
              </p>
              {parsed.qualifications?.length ? (
                parsed.qualifications.map((q, idx) => (
                  <p key={idx} className="bullet-line">
                    &bull; {q}
                  </p>
                ))
              ) : (
                <p className="muted-caption">No explicit degree line parsed.</p>
              )}
              <p>
                <strong>Top Important NLP Keywords:</strong>
              </p>
              <SkillPills items={parsed.important_keywords} variant="neutral" />
            </>
          ) : (
            <p className="muted-caption">
              Enter a job description and click <strong>Save &amp; Analyze JD</strong>.
            </p>
          )}
        </div>
      </div>
    </>
  );
}
