import { Suspense, lazy, useEffect, type ReactNode } from "react";
import { HashRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "./hooks/useAuth";
import { EnterpriseAppLayout } from "./layouts/EnterpriseAppLayout";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { LoadingScreen } from "./components/ui/LoadingScreen/LoadingScreen";
import { InterviewSessionProvider } from "./providers/InterviewSessionProvider";
import { DashboardPreview } from "./pages/DashboardPreview";
import { ComponentPreview } from "./pages/ComponentPreview";

const LandingPage = lazy(() => import("./pages/LandingPage"));
const Login = lazy(() => import("./pages/Login"));
const Signup = lazy(() => import("./pages/Signup"));
const InviteLandingPage = lazy(() => import("./pages/InviteLandingPage"));

const CandidateIntelligencePage = lazy(() => import("./dashboard/CandidateIntelligencePage"));
const RecruiterOperationsPage = lazy(() => import("./dashboard/RecruiterOperationsPage"));
const RecruiterJobsPage = lazy(() => import("./recruiter/RecruiterJobsPage"));
const RecruiterJobPage = lazy(() => import("./recruiter/RecruiterJobPage"));
const RecruiterCandidatesPage = lazy(() => import("./recruiter/RecruiterCandidatesPage"));
const RecruiterInterviewsPage = lazy(() => import("./recruiter/RecruiterInterviewsPage"));
const RecruiterInterviewReportPage = lazy(() => import("./recruiter/RecruiterInterviewReportPage"));
const TalentPage = lazy(() => import("./recruiter/TalentPage"));
const TalentProfilePage = lazy(() => import("./recruiter/TalentProfilePage"));
const MessagesPage = lazy(() => import("./pages/MessagesPage"));
const AdminCommandCenterPage = lazy(() => import("./admin/AdminCommandCenterPage"));
const AdminAuditLogsPage = lazy(() => import("./admin/AdminAuditLogsPage"));
const AdminExperimentsPage = lazy(() => import("./admin/AdminExperimentsPage"));
const RbacAccessControlPage = lazy(() => import("./admin/RbacAccessControlPage"));
const AnalyticsIntelligencePage = lazy(() => import("./analytics/AnalyticsIntelligencePage"));

const CandidateProfile = lazy(() => import("./pages/CandidateProfile"));
const CandidateJobs = lazy(() => import("./pages/CandidateJobs"));
const Interviews = lazy(() => import("./pages/Interviews"));
const CandidateNotifications = lazy(() => import("./pages/CandidateNotifications"));
const InterviewPage = lazy(() => import("./pages/InterviewPage"));
const CandidateInterviewReport = lazy(() => import("./pages/CandidateInterviewReport"));


function RoleHomeRedirect() {
  const { user } = useAuth();
  if (user?.role === "admin") return <Navigate to="/admin" replace />;
  if (user?.role === "recruiter") return <Navigate to="/recruiter" replace />;
  return <Navigate to="/candidate" replace />;
}

function ProtectedRoute({ children, allowedRoles }: { children: ReactNode; allowedRoles?: string[] }) {
  const { isAuthenticated, user } = useAuth();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (allowedRoles && user?.role && !allowedRoles.includes(user.role)) return <RoleHomeRedirect />;
  return <>{children}</>;
}

/** Candidates and recruiters share this address but see different pages. */
function InterviewsRoute() {
  const { user } = useAuth();
  return user?.role === "candidate" ? <Interviews /> : <RecruiterInterviewsPage />;
}

function JobsRoute() {
  const { user } = useAuth();
  return user?.role === "candidate" ? <CandidateJobs /> : <RecruiterJobsPage />;
}

function SignupRoute() {
  const { isAuthenticated } = useAuth();
  const invited = Boolean((useLocation().state as { inviteToken?: string } | null)?.inviteToken);
  if (!isAuthenticated) return <Signup />;
  // An invited signup continues to the interview waiting for it.
  return invited ? <Navigate to="/interviews" replace /> : <RoleHomeRedirect />;
}

function LogoutRoute() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    logout();
    navigate("/", { replace: true });
  }, [logout, navigate]);

  return <LoadingScreen />;
}

function AppContent() {
  const { isLoading, isAuthenticated } = useAuth();

  if (isLoading) return <LoadingScreen />;

  return (
    <Suspense fallback={<LoadingScreen />}>
      <Routes>
        <Route path="/" element={isAuthenticated ? <RoleHomeRedirect /> : <LandingPage />} />
        <Route path="/login" element={isAuthenticated ? <RoleHomeRedirect /> : <Login />} />
        <Route path="/signup" element={<SignupRoute />} />
        <Route path="/invite/:token" element={<InviteLandingPage />} />

        <Route
          element={
            <ProtectedRoute>
              <EnterpriseAppLayout />
            </ProtectedRoute>
          }
        >
          {/* Candidate Routes */}
          <Route path="/candidate" element={<CandidateIntelligencePage />} />
            <Route path="/profile" element={<ProtectedRoute allowedRoles={["candidate"]}><CandidateProfile /></ProtectedRoute>} />
            <Route path="/interviews" element={<InterviewsRoute />} />
            <Route path="/mock-interview" element={<Navigate to="/interviews" replace />} />
            <Route path="/interview-history" element={<Navigate to="/interviews" replace />} />
            <Route path="/notifications" element={<ProtectedRoute allowedRoles={["candidate"]}><CandidateNotifications /></ProtectedRoute>} />
          
          {/* Recruiter Routes */}
          <Route path="/recruiter" element={<RecruiterOperationsPage />} />
          <Route path="/jobs" element={<JobsRoute />} />
          <Route path="/jobs/:jobId" element={<ProtectedRoute allowedRoles={["recruiter", "admin"]}><RecruiterJobPage /></ProtectedRoute>} />
          <Route path="/candidates" element={<ProtectedRoute allowedRoles={["recruiter", "admin"]}><RecruiterCandidatesPage /></ProtectedRoute>} />
          <Route path="/recruiter/interviews/:interviewId" element={<ProtectedRoute allowedRoles={["recruiter", "admin"]}><RecruiterInterviewReportPage /></ProtectedRoute>} />
          <Route path="/talent" element={<ProtectedRoute allowedRoles={["recruiter", "admin"]}><TalentPage /></ProtectedRoute>} />
          <Route path="/talent/:profileId" element={<ProtectedRoute allowedRoles={["recruiter", "admin"]}><TalentProfilePage /></ProtectedRoute>} />
          <Route path="/messages/:conversationId?" element={<MessagesPage />} />
          <Route path="/analytics" element={<AnalyticsIntelligencePage />} />
          
          {/* Admin Routes */}
          <Route path="/admin" element={<AdminCommandCenterPage />} />
          <Route path="/rbac" element={<RbacAccessControlPage />} />
          <Route path="/audit-logs" element={<AdminAuditLogsPage />} />
          <Route path="/experiments" element={<AdminExperimentsPage />} />
          
          {/* New OS Shell Previews */}
          <Route path="/dashboard-preview" element={<DashboardPreview />} />
          <Route path="/components" element={<ComponentPreview />} />
        </Route>

        <Route
          path="/interview-session"
          element={
            <ProtectedRoute>
              <InterviewSessionProvider>
                <InterviewPage />
              </InterviewSessionProvider>
            </ProtectedRoute>
          }
        />
        <Route
          path="/report/:sessionId?"
          element={
            <ProtectedRoute>
              <CandidateInterviewReport />
            </ProtectedRoute>
          }
        />

        <Route path="/dashboard" element={<RoleHomeRedirect />} />
        <Route path="/logout" element={<LogoutRoute />} />
        <Route path="*" element={<Navigate to={isAuthenticated ? "/dashboard" : "/"} replace />} />
      </Routes>
    </Suspense>
  );
}

import { RuntimeInspector } from "./features/developer/RuntimeInspector/RuntimeInspector";

export default function App() {
  return (
    <ErrorBoundary>
      <HashRouter>
        <AppContent />
        <RuntimeInspector />
      </HashRouter>
    </ErrorBoundary>
  );
}

