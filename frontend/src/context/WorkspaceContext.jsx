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
  const [templates, setTemplates] = useState([]);
  const [bundle, setBundle] = useState(null);
  const [maskPii, setMaskPii] = useState(true);
  const [preferSpacy, setPreferSpacy] = useState(false);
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
        const [resData, jdData, tplData, scrData] = await Promise.all([
          api.listResumes(reveal),
          api.getJd(),
          api.listJdTemplates(),
          api.getLatestScreening(),
        ]);
        const nextResumes = resData.resumes || [];
        const nextBundle = scrData.bundle || null;
        setResumes(nextResumes);
        setJd(jdData.jd || null);
        setTemplates(tplData.templates || []);
        setBundle(nextBundle);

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
      setTemplates([]);
      setBundle(null);
      setSelectedResumeId(null);
      setSelectedCandidateId(null);
    }
  }, [user, refreshWorkspace]);

  const runScreening = useCallback(
    async (nClusters = 3) => {
      setProgress({
        visible: true,
        pct: 30,
        label: "Running NLP preprocessing & TF-IDF extraction...",
      });
      try {
        const res = await api.runScreening({
          n_clusters: nClusters,
          prefer_spacy: preferSpacy,
        });
        setProgress({
          visible: true,
          pct: 90,
          label: "Updating rankings, classification, and clusters...",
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
    [preferSpacy, showToast]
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
      await runScreening(3);
    } catch (err) {
      setProgress({ visible: false, pct: 0, label: "" });
      showToast(err.message, true);
    }
  }, [refreshWorkspace, runScreening, showToast]);

  const toggleMaskPii = useCallback(
    async (nextMask) => {
      setMaskPii(nextMask);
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
        templates,
        bundle,
        setBundle,
        maskPii,
        toggleMaskPii,
        preferSpacy,
        setPreferSpacy,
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
