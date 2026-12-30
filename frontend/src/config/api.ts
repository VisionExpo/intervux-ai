export const API = {
  candidates: "/api/candidate",
  jobPosts: "/api/job-posts",
  jobPost: (id: string) => `/api/job-posts/${encodeURIComponent(id)}`,
  jobApplications: (id: string) => `/api/job-posts/${encodeURIComponent(id)}/applications`,
  jobs: {
    list: "/api/candidate/jobs",
    apply: (id: string) => `/api/candidate/jobs/${encodeURIComponent(id)}/apply`,
  },
  interviews: "/api/candidate/mock-interview",
  recruiter: {
    dashboard: "/api/dashboard",
    candidates: "/api/candidates",
    invite: "/api/candidates/invite",
    inviteLink: (id: string) => `/api/candidates/${encodeURIComponent(id)}/generate-link`,
    interviews: "/api/interviews",
    interview: (id: string) => `/api/interview/${encodeURIComponent(id)}`,
  },
  talent: {
    search: "/api/talent",
    profile: (id: string | number) => `/api/talent/${id}`,
    resume: (id: string | number) => `/api/talent/${id}/resume`,
    inviteToApply: (id: string | number) => `/api/talent/${id}/invite-to-apply`,
  },
  messages: {
    list: "/api/messages",
    unread: "/api/messages/unread",
    conversation: (id: string | number) => `/api/messages/${id}`,
    toCandidate: (profileId: string | number) => `/api/messages/to-candidate/${profileId}`,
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
