/* ── API Response Types — Intervux AI ── */

export interface UserProfile {
  id: string;
  email: string;
  name: string;
  role: "candidate" | "recruiter" | "admin";
}

export interface CandidateProfileResponse {
  id: number;
  user_id: string;
  name: string;
  skills: string[];
  experience_years: number | null;
  education: string | null;
  resume_url: string | null;
  resume_score: number | null;
  interview_score: number | null;
  profile_score: number | null;
  github_url: string | null;
  linkedin_url: string | null;
  mock_interviews_remaining: number;
  visible_to_recruiters: boolean;
  created_at: string;
}

export interface CandidateDashboardData {
  profile_score: number;
  resume_score: number;
  mock_interview_score: number;
  mock_interviews_remaining: number;
  recent_activity: string[];
  checklist?: { task: string; done: boolean }[];
}

export interface JobPost {
  id: string;
  title: string;
  description: string | null;
  required_skills: string[];
  experience_level: string;
  /** Match score that earns an interview invite; null when candidates cannot apply. */
  pass_mark: number | null;
  status: "draft" | "active" | "closed" | "archived";
  created_at: string;
}

/** An application as the job's recruiter sees it. */
export interface JobApplication {
  id: string;
  name: string;
  email: string;
  score: number;
  pass_mark: number;
  matched_skills: string[];
  missing_skills: string[];
  selected: boolean;
  created_at: string;
}

/** A job as candidates see it. */
export interface CandidateJob {
  id: string;
  title: string;
  description: string;
  required_skills: string[];
  experience_level: string;
  location: string | null;
  employment_type: string | null;
  /** A recruiter asked this candidate to apply. */
  invited: boolean;
  application: {
    score: number;
    selected: boolean;
    missing_skills: string[];
    interview_status: string | null;
  } | null;
}

export interface RecruiterCandidate {
  id: string;
  name: string;
  email: string;
  role: string;
  status: string;
  /** Path of the invite link, while it can still be accepted. */
  interview_link: string | null;
  /** Latest finished interview; null until there is one. */
  interview_id: string | null;
  score: number | null;
  /** Their profile, once they have finished an interview for you. */
  profile_id: number | null;
}

/** A candidate who chose to be visible to recruiters. */
export interface TalentSummary {
  id: number;
  name: string;
  skills: string[];
  experience_years: number | null;
  education: string | null;
}

export interface TalentProfile extends TalentSummary {
  github_url: string | null;
  linkedin_url: string | null;
  has_resume: boolean;
  /** Only after they have interviewed for one of your jobs, like messaging. */
  email: string | null;
  can_message: boolean;
  interviews: { id: string; role: string; overall_score: number; completed_at: string }[];
  /** Jobs you asked them to apply to. */
  invites: { job_post_id: string; job_title: string; applied: boolean }[];
}

export interface ConversationSummary {
  id: number;
  with_name: string;
  last_message: string;
  last_message_at: string;
  unread: number;
}

export interface Conversation {
  id: number;
  with_name: string;
  /** The candidate's profile; null when you are the candidate. */
  profile_id: number | null;
  messages: { id: number; mine: boolean; body: string; created_at: string }[];
}

/** Scores are 0-100. */
export interface RecruiterInterview {
  id: string;
  candidate_id: string;
  role: string;
  overall_score: number;
  technical_score: number;
  communication_score: number;
  problem_solving_score: number;
  started_at: string;
  completed_at: string;
}

export interface RecruiterInterviewListItem extends RecruiterInterview {
  candidate_name: string;
}

export interface RecruiterInterviewReport {
  candidate: { id: string; name: string; email: string; role: string; profile_id: number | null };
  interview: RecruiterInterview;
  /** Question scores are 0-10. */
  questions: { id: string; question: string; answer: string; score: number; feedback: string }[];
}

export interface RecruiterDashboardData {
  stats: {
    openRoles: string;
    activeCandidates: string;
    avgTime: string;
    alignmentScore: string;
  };
  pipeline: { stage: string; count: number }[];
  candidates: RecruiterCandidate[];
  activity_stream: string[];
}

export interface AdminDashboardData {
  accuracy: number;
  latency_ms: number;
  token_usage: number;
  active_users: number;
  model_performance: {
    model: string;
    score: number;
  }[];
  stats?: {
    hiringDecisions: string;
    modelConfidence: string;
    scoringDrift: string;
    uptime: string;
  };
  audit_logs?: string[];
  health?: { label: string; status: string }[];
  confidence_trend?: { day: string; confidence: number; drift: number }[];
}

export interface ResumeUploadResponse {
  resume_url: string;
  resume_score: number;
  skills: string[];
  strengths: string[];
  weaknesses: string[];
}
