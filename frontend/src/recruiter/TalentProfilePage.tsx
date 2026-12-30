import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Button } from "../components/ui/Button/Button";
import { MessageForm } from "../components/ui/MessageForm";
import { SurfaceCard } from "../components/ui/SurfaceCard";
import { API } from "../config/api";
import { authFetch } from "../hooks/authFetch";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { JobPost, TalentProfile } from "../types/api";
import { formatUtcDate } from "../utils/formatUtcDate";
import { openFile } from "../utils/openFile";
import { RecruiterPage } from "./RecruiterPage";

const json = { "Content-Type": "application/json" };
const link = "text-[var(--accent-ocean)] font-bold hover:underline";

export default function TalentProfilePage() {
  usePageMeta("Candidate profile | Intervux AI", "Skills, experience, and interviews of one candidate.");
  const { profileId = "" } = useParams<{ profileId: string }>();
  const navigate = useNavigate();
  const profile = useApi<TalentProfile>(API.talent.profile(profileId));
  const jobs = useApi<JobPost[]>(`${API.jobPosts}?limit=100&status=active`);
  const [jobId, setJobId] = useState("");
  const [busy, setBusy] = useState(false);
  const [inviteError, setInviteError] = useState("");
  const [resumeError, setResumeError] = useState("");

  const person = profile.data;
  const invited = new Set(person?.invites.map((invite) => invite.job_post_id));
  const openJobs = (jobs.data ?? []).filter((job) => job.pass_mark !== null && !invited.has(job.id));

  const invite = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setInviteError("");
    try {
      await authFetch(API.talent.inviteToApply(profileId), {
        method: "POST",
        headers: json,
        body: JSON.stringify({ job_post_id: jobId }),
      });
      setJobId("");
      profile.reload();
    } catch (err) {
      setInviteError(err instanceof Error ? err.message : "Could not send the invite");
    } finally {
      setBusy(false);
    }
  };

  const send = async (body: string) => {
    const sent = await authFetch<{ conversation_id: number }>(API.messages.toCandidate(profileId), {
      method: "POST",
      headers: json,
      body: JSON.stringify({ body }),
    });
    navigate(`/messages/${sent.conversation_id}`);
  };

  const showResume = () => {
    setResumeError("");
    openFile(API.talent.resume(profileId)).catch((err: Error) => setResumeError(err.message));
  };

  return (
    <RecruiterPage title={person?.name ?? "Candidate"} loading={profile.loading || jobs.loading} error={profile.error ?? jobs.error}>
      {person && (
        <>
          <SurfaceCard
            title="Profile"
            subtitle={person.email ?? undefined}
            action={person.has_resume && <Button variant="secondary" onClick={showResume}>Open resume</Button>}
          >
            <p>Skills: {person.skills.join(", ") || "none listed"}</p>
            <p className="mt-2">Experience: {person.experience_years == null ? "not filled in" : `${person.experience_years} years`}</p>
            <p className="mt-2">Education: {person.education || "not filled in"}</p>
            {(person.github_url || person.linkedin_url) && (
              <p className="mt-2 flex gap-4">
                {person.github_url && <a href={person.github_url} target="_blank" rel="noopener noreferrer" className={link}>GitHub</a>}
                {person.linkedin_url && <a href={person.linkedin_url} target="_blank" rel="noopener noreferrer" className={link}>LinkedIn</a>}
              </p>
            )}
            {resumeError && <p role="alert" className="mt-3 text-[var(--accent-danger)]">{resumeError}</p>}
          </SurfaceCard>

          <SurfaceCard title="Interviews for your jobs">
            {person.interviews.length === 0 ? <p>None yet.</p> : (
              <ul className="list-none p-0 m-0 flex flex-col gap-2">
                {person.interviews.map((interview) => (
                  <li key={interview.id}>
                    <Link to={`/recruiter/interviews/${interview.id}`} className={link}>{interview.role}</Link>
                    {`: ${interview.overall_score.toFixed(0)} of 100, finished ${formatUtcDate(interview.completed_at)}`}
                  </li>
                ))}
              </ul>
            )}
          </SurfaceCard>

          <SurfaceCard title="Invite to apply" subtitle="They get a notification in the app. They still apply, and their match score still decides whether they get an interview.">
            {person.invites.length > 0 && (
              <ul className="list-none p-0 m-0 mb-4 flex flex-col gap-2">
                {person.invites.map((item) => (
                  <li key={item.job_post_id}>
                    <Link to={`/jobs/${item.job_post_id}`} className={link}>{item.job_title}</Link>: {item.applied ? "applied" : "invited, not applied yet"}
                  </li>
                ))}
              </ul>
            )}
            {openJobs.length === 0 ? (
              <p>You have no other job to invite them to. A job takes applications when it is active and has a pass mark. <Link to="/jobs" className={link}>Go to jobs</Link></p>
            ) : (
              <form aria-label="Invite to apply" onSubmit={invite} className="flex flex-wrap items-end gap-4">
                <label className="flex flex-col gap-2 text-sm font-medium text-[var(--text-secondary)]">
                  Job
                  <select
                    required
                    value={jobId}
                    onChange={(event) => setJobId(event.target.value)}
                    className="rounded-[var(--radius-md)] bg-[var(--bg-ocean-elevated)] border border-[var(--border-glass)] p-3 text-[var(--text-primary)]"
                  >
                    <option value="">Choose a job</option>
                    {openJobs.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}
                  </select>
                </label>
                <Button type="submit" disabled={busy || !jobId}>{busy ? "Inviting..." : "Invite to apply"}</Button>
              </form>
            )}
            {inviteError && <p role="alert" className="mt-3 text-[var(--accent-danger)]">{inviteError}</p>}
          </SurfaceCard>

          <SurfaceCard title="Message">
            {person.can_message
              ? <MessageForm label={`Write to ${person.name}`} onSend={send} />
              : <p>You can message {person.name} after they finish an interview for one of your jobs.</p>}
          </SurfaceCard>
        </>
      )}
    </RecruiterPage>
  );
}
