export const API = {
  candidates: "/api/candidate",
  jobPosts: "/api/job-posts",
  interviews: "/api/candidate/mock-interview",
  recruiter: {
    dashboard: "/api/dashboard",
    candidates: "/api/candidates",
    interviews: "/api/interviews",
    interview: (id: string) => `/api/interview/${encodeURIComponent(id)}`,
  },
  admin: {
    dashboard: "/api/admin/evaluation-dashboard",
    auditLogs: "/api/admin/audit-logs",
  },
  invite: {
    validate: (token: string) => `/api/candidate/invite/validate/${encodeURIComponent(token)}`,
    accept: "/api/candidate/invite/accept",
  },
  invitations: {
    list: "/api/candidate/invitations",
    start: (id: string) => `/api/candidate/invitations/${encodeURIComponent(id)}/start`,
  },
  auth: {
    login: "/api/auth/login",
    signup: "/api/candidate/signup",
    me: "/api/auth/me",
  },
  profile: {
    candidate: "/api/candidate/profile",
    resume: "/api/candidate/resume",
  },
  notifications: "/api/candidate/notifications",
};
