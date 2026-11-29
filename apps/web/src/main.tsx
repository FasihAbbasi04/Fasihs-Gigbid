import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./styles.css";
import { AuthProvider, useAuth } from "./lib/auth";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { LoginPage } from "./app/LoginPage";
import { OnboardingPage } from "./app/OnboardingPage";
import { InboxPage } from "./app/InboxPage";
import { JobPage } from "./app/JobPage";
import { StudioPage } from "./app/StudioPage";
import { ApprovalsPage } from "./app/ApprovalsPage";
import { PipelinePage } from "./app/PipelinePage";
import { MessagesPage } from "./app/MessagesPage";
import { RunPage, RunsPage } from "./app/RunsPage";
import { AnalyticsPage } from "./app/AnalyticsPage";
import { SettingsPage } from "./app/SettingsPage";

function App() {
  const { me, loading } = useAuth();
  if (loading) return <div className="page"><Loading rows={4} /></div>;
  if (!me) return <LoginPage />;
  if (!me.settings.onboarded) {
    return (
      <Routes>
        <Route path="*" element={<OnboardingPage />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<InboxPage />} />
        <Route path="jobs/:jobId" element={<JobPage />} />
        <Route path="studio/:threadId" element={<StudioPage />} />
        <Route path="approvals" element={<ApprovalsPage />} />
        <Route path="pipeline" element={<PipelinePage />} />
        <Route path="messages" element={<MessagesPage />} />
        <Route path="runs" element={<RunsPage />} />
        <Route path="runs/:threadId" element={<RunPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="onboarding" element={<OnboardingPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
