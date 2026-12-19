import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { WorkspaceProvider } from "./context/WorkspaceContext";
import AboutProjectPage from "./pages/AboutProjectPage";
import AuthPage from "./pages/AuthPage";
import CandidateProfilePage from "./pages/CandidateProfilePage";
import CandidateRankingPage from "./pages/CandidateRankingPage";
import ClassificationPage from "./pages/ClassificationPage";
import ClusteringPage from "./pages/ClusteringPage";
import DashboardPage from "./pages/DashboardPage";
import EligibilityCheckerPage from "./pages/EligibilityCheckerPage";
import JobRecommendationsPage from "./pages/JobRecommendationsPage";
import JobRequirementsPage from "./pages/JobRequirementsPage";
import ReportsPage from "./pages/ReportsPage";
import ResumeAnalysisPage from "./pages/ResumeAnalysisPage";
import ResumeScorePage from "./pages/ResumeScorePage";
import SettingsPage from "./pages/SettingsPage";
import SkillGapAnalysisPage from "./pages/SkillGapAnalysisPage";
import UploadResumesPage from "./pages/UploadResumesPage";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <WorkspaceProvider>
          <Routes>
            <Route path="/login" element={<AuthPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="upload" element={<UploadResumesPage />} />
              <Route path="score" element={<ResumeScorePage />} />
              <Route path="jobs" element={<JobRequirementsPage />} />
              <Route path="eligibility" element={<EligibilityCheckerPage />} />
              <Route path="recommendations" element={<JobRecommendationsPage />} />
              <Route path="skill-gap" element={<SkillGapAnalysisPage />} />
              <Route path="ranking" element={<CandidateRankingPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="settings" element={<SettingsPage />} />

              {/* Legacy & Deep-Link Routes Preserved */}
              <Route path="jd" element={<JobRequirementsPage />} />
              <Route path="analysis" element={<ResumeAnalysisPage />} />
              <Route path="classification" element={<ClassificationPage />} />
              <Route path="clustering" element={<ClusteringPage />} />
              <Route path="profile" element={<CandidateProfilePage />} />
              <Route path="about" element={<AboutProjectPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </WorkspaceProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
