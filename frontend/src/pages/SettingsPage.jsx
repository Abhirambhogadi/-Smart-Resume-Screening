import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import PageBanner from "../components/PageBanner";
import { useAuth } from "../context/AuthContext";
import { useWorkspace } from "../context/WorkspaceContext";

export default function SettingsPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { preferences, updatePreferences, showToast } = useWorkspace();

  const [maskPii, setMaskPii] = useState(true);
  const [preferSpacy, setPreferSpacy] = useState(false);
  const [defaultClusters, setDefaultClusters] = useState(3);
  const [cvFolds, setCvFolds] = useState(5);
  const [systemInfo, setSystemInfo] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setMaskPii(preferences.mask_pii ?? true);
    setPreferSpacy(preferences.prefer_spacy ?? false);
    setDefaultClusters(preferences.default_clusters ?? 3);
    setCvFolds(preferences.cv_folds ?? 5);
  }, [preferences]);

  useEffect(() => {
    api
      .getSettings()
      .then((data) => setSystemInfo(data.system))
      .catch(() => null);
  }, []);

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await updatePreferences({
        mask_pii: maskPii,
        prefer_spacy: preferSpacy,
        default_clusters: Number(defaultClusters),
        cv_folds: Number(cvFolds),
      });
      showToast("Recruiter preferences saved persistently.");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageBanner
        title="Platform Settings & Privacy"
        subtitle="Configure PII protection, NLP preprocessing backend, clustering defaults, and inspect account & database persistence status."
      />

      <div className="grid-2">
        <div className="card">
          <h3>Screening &amp; Privacy Preferences</h3>
          <form onSubmit={handleSaveSettings}>
            <label className="toggle-row">
              <input
                type="checkbox"
                checked={maskPii}
                onChange={(e) => setMaskPii(e.target.checked)}
              />
              <span>Mask Candidate PII (Email &amp; Phone) by Default</span>
            </label>

            <label className="toggle-row">
              <input
                type="checkbox"
                checked={preferSpacy}
                onChange={(e) => setPreferSpacy(e.target.checked)}
              />
              <span>Prefer spaCy NLP Pipeline (NLTK fallback if model absent)</span>
            </label>

            <label className="field-label" htmlFor="pref-clusters" style={{ marginTop: "0.75rem" }}>
              Default K-Means Clusters (K): <strong>{defaultClusters}</strong>
            </label>
            <input
              id="pref-clusters"
              type="range"
              min="2"
              max="10"
              step="1"
              value={defaultClusters}
              onChange={(e) => setDefaultClusters(Number(e.target.value))}
            />

            <label className="field-label" htmlFor="pref-cv" style={{ marginTop: "0.5rem" }}>
              Logistic Regression Cross-Validation Folds: <strong>{cvFolds}</strong>
            </label>
            <input
              id="pref-cv"
              type="range"
              min="2"
              max="6"
              step="1"
              value={cvFolds}
              onChange={(e) => setCvFolds(Number(e.target.value))}
            />

            <div className="btn-row">
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving Settings..." : "Save Preferences"}
              </button>
            </div>
          </form>
        </div>

        <div className="card">
          <h3>Recruiter Account &amp; System Status</h3>
          <p>
            <strong>Signed In As:</strong> {user?.full_name} (@{user?.username})
          </p>
          <p>
            <strong>Email:</strong> {user?.email} &bull; <strong>Role:</strong>{" "}
            {user?.role || "recruiter"}
          </p>
          {systemInfo ? (
            <>
              <p>
                <strong>Database Engine:</strong>{" "}
                <code>{systemInfo.database}</code> &bull;{" "}
                <strong>Persistent Storage:</strong>{" "}
                {systemInfo.persistent_storage ? "Enabled" : "Ephemeral (/tmp)"}
              </p>
              <p>
                <strong>Supported Resume Formats:</strong>{" "}
                {(systemInfo.supported_formats || []).join(", ")}
              </p>
            </>
          ) : null}

          <div className="btn-row">
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => navigate("/about")}
            >
              About System Architecture
            </button>
            <button
              type="button"
              className="btn btn-danger-outline"
              onClick={logout}
            >
              Sign Out
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
