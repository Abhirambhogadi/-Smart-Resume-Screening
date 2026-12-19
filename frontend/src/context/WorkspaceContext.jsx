import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "./AuthContext";

const WorkspaceContext = createContext(null);

export const HUMAN_REVIEW_STATUSES = [
  "Pending Review",
  "Shortlisted (Human Verified)",
  "Hold / Further Interview",
  "Not Selected (Human Reviewed)",
];

export function WorkspaceProvider({ children }) {
  const { user } = useAuth();
  const [resumes, setResumes] = useState([]);
  const [jd, setJd] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [activeJobId, setActiveJobId] = useState(null);
  const [templates, setTemplates] = useState([]);
  const [bundle, setBundle] = useState(null);
  const [maskPii, setMaskPii] = useState(true);
  const [preferSpacy, setPreferSpacy] = useState(false);
  const [preferences, setPreferences] = useState({
    mask_pii: true,
    prefer_spacy: false,
    default_clusters: 3,
    cv_folds: 5,
  });
  const [selectedResumeId, setSelectedResumeId] = useState(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState(null);
  const [chartVersion, setChartVersion] = useState(Date.now());
  const [loadingWorkspace, setLoadingWorkspace] = useState(false);
  const [progress, setProgress] = useState({ visible: false, pct: 0, label: "" });
  const [toast, setToast] = useState(null);

  const showToast = useCallback((message, isError = false) => {
    setToast({ message, isError, id: Date.now() });
  }, []);

  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 3800);
    return () => clearTimeout(timer);
  }, [toast]);

  const refreshWorkspace = useCallback(
    async (overrideRevealPii) => {
      if (!user) return;
      const reveal = overrideRevealPii !== undefined ? overrideRevealPii : !maskPii;
      setLoadingWorkspace(true);
      try {
        const [resData, jdData, jobsData, tplData, scrData, settingsData] = await Promise.all([
          api.listResumes(reveal),
          api.getJd(),
          api.listJobs(),
          api.listJdTemplates(),
          api.getLatestScreening(),
          api.getSettings().catch(() => null),
        ]);
        const nextResumes = resData.resumes || [];
        const nextBundle = scrData.bundle || null;
        setResumes(nextResumes);
        setJd(jdData.jd || null);
        setJobs(jobsData.jobs || []);
        setActiveJobId(jobsData.active_job_id || null);
        setTemplates(tplData.templates || []);
        setBundle(nextBundle);

        if (settingsData?.preferences) {
          setPreferences(settingsData.preferences);
          if (overrideRevealPii === undefined) {
            setMaskPii(settingsData.preferences.mask_pii ?? true);
          }
          setPreferSpacy(settingsData.preferences.prefer_spacy ?? false);
        }

        if (nextResumes.length) {
          setSelectedResumeId((prev) =>
            nextResumes.some((r) => r.resume_id === prev) ? prev : nextResumes[0].resume_id
          );
        } else {
          setSelectedResumeId(null);
        }

        if (nextBundle?.ranked_matches?.length) {
          setSelectedCandidateId((prev) =>
            nextBundle.ranked_matches.some((m) => m.resume_id === prev)
              ? prev
              : nextBundle.ranked_matches[0].resume_id
          );
        } else {
          setSelectedCandidateId(null);
        }
        setChartVersion(Date.now());
      } catch (err) {
        showToast(err.message, true);
      } finally {
        setLoadingWorkspace(false);
      }
    },
    [user, maskPii, showToast]
  );

  useEffect(() => {
    if (user) {
      refreshWorkspace();
    } else {
      setResumes([]);
      setJd(null);
      setJobs([]);
      setActiveJobId(null);
      setTemplates([]);
      setBundle(null);
      setSelectedResumeId(null);
      setSelectedCandidateId(null);
    }
  }, [user, refreshWorkspace]);

  const runScreening = useCallback(
    async (nClusters) => {
      const targetK = nClusters ?? preferences.default_clusters ?? 3;
      setProgress({
        visible: true,
        pct: 30,
        label: "Running NLP preprocessing, TF-IDF extraction, scoring & eligibility checks...",
      });
      try {
        const res = await api.runScreening({
          n_clusters: targetK,
          prefer_spacy: preferSpacy,
        });
        setProgress({
          visible: true,
          pct: 90,
          label: "Updating rankings, eligibility, classification, and clusters...",
        });
        setBundle(res.bundle);
        if (res.bundle?.ranked_matches?.length) {
          setSelectedCandidateId(res.bundle.ranked_matches[0].resume_id);
        }
        setChartVersion(Date.now());
        showToast(`Screened ${res.bundle.ranked_matches.length} candidate(s) successfully.`);
        return res.bundle;
      } catch (err) {
        showToast(err.message, true);
        throw err;
      } finally {
        setProgress({ visible: false, pct: 0, label: "" });
      }
    },
    [preferSpacy, preferences.default_clusters, showToast]
  );

  const loadSamplesAndScreen = useCallback(async () => {
    setProgress({
      visible: true,
      pct: 25,
      label: "Parsing sample PDF, DOCX, and TXT resumes...",
    });
    try {
      await api.loadSampleResumes();
      await refreshWorkspace();
      await runScreening(preferences.default_clusters ?? 3);
    } catch (err) {
      setProgress({ visible: false, pct: 0, label: "" });
      showToast(err.message, true);
    }
  }, [refreshWorkspace, runScreening, preferences.default_clusters, showToast]);

  const quickReviewCandidate = useCallback(
    async (resumeId, status, notes = "") => {
      try {
        const updated = await api.updateCandidateReview(resumeId, { status, notes });
        setBundle((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            ranked_matches: prev.ranked_matches.map((item) =>
              item.resume_id === resumeId
                ? {
                    ...item,
                    human_review_status: updated.status,
                    reviewer_notes: updated.notes !== undefined ? updated.notes : item.reviewer_notes,
                  }
                : item
            ),
          };
        });
        showToast(`Updated candidate status to "${updated.status}".`);
      } catch (err) {
        showToast(err.message, true);
      }
    },
    [showToast]
  );

  const updatePreferences = useCallback(
    async (updates) => {
      const res = await api.updateSettings(updates);
      setPreferences(res.preferences);
      if (updates.mask_pii !== undefined) {
        setMaskPii(res.preferences.mask_pii);
        await refreshWorkspace(!res.preferences.mask_pii);
      }
      if (updates.prefer_spacy !== undefined) {
        setPreferSpacy(res.preferences.prefer_spacy);
      }
      return res.preferences;
    },
    [refreshWorkspace]
  );

  const toggleMaskPii = useCallback(
    async (nextMask) => {
      setMaskPii(nextMask);
      await api.updateSettings({ mask_pii: nextMask }).catch(() => null);
      await refreshWorkspace(!nextMask);
    },
    [refreshWorkspace]
  );

  return (
    <WorkspaceContext.Provider
      value={{
        resumes,
        setResumes,
        jd,
        setJd,
        jobs,
        setJobs,
        activeJobId,
        setActiveJobId,
        templates,
        bundle,
        setBundle,
        maskPii,
        toggleMaskPii,
        preferSpacy,
        setPreferSpacy,
        preferences,
        updatePreferences,
        selectedResumeId,
        setSelectedResumeId,
        selectedCandidateId,
        setSelectedCandidateId,
        chartVersion,
        setChartVersion,
        loadingWorkspace,
        progress,
        setProgress,
        toast,
        showToast,
        refreshWorkspace,
        runScreening,
        loadSamplesAndScreen,
        quickReviewCandidate,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}
