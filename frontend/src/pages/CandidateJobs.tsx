import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ClipboardList } from "lucide-react";
import { Button } from "../components/ui/Button/Button";
import { SurfaceCard } from "../components/ui/SurfaceCard";
import { API } from "../config/api";
import { authFetch } from "../hooks/authFetch";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { CandidateJob, CandidateProfileResponse } from "../types/api";
import styles from "./Interviews.module.css";

const link = "text-[var(--accent-ocean)] font-bold hover:underline";

function Outcome({ application, justApplied }: { application: NonNullable<CandidateJob["application"]>; justApplied: boolean }) {
  const region = useRef<HTMLDivElement>(null);
  // The Apply button that had the focus is gone, so move the focus to the result.
  useEffect(() => { if (justApplied) region.current?.focus(); }, [justApplied]);
  const { score, selected, interview_status: interview, missing_skills: missing } = application;
  return (
    <div role="status" ref={region} tabIndex={-1}>
      <p className="font-bold text-[var(--text-primary)]">
        {selected ? "You are selected for an interview" : "Applied, but not selected"} (match score {score} of 100)
      </p>
      {missing.length > 0 && <p className="mt-1 text-sm text-[var(--text-secondary)]">Not found in your profile: {missing.join(", ")}</p>}
      {selected && (
        <p className="mt-2">
          {interview === "completed" ? "You have finished the interview."
            : interview === "cancelled" ? "The recruiter has withdrawn the interview."
            : <Link to="/interviews" className={link}>Go to your interview</Link>}
        </p>
      )}
    </div>
  );
}

export default function CandidateJobs() {
  usePageMeta("Jobs | Intervux AI", "Apply to open jobs.");
  const jobs = useApi<CandidateJob[]>(`${API.jobs.list}?limit=100`);
  const profile = useApi<CandidateProfileResponse>(API.profile.candidate);
  const [applying, setApplying] = useState<string | null>(null);
  const [appliedTo, setAppliedTo] = useState<string | null>(null);
  const [failure, setFailure] = useState<{ jobId: string; message: string } | null>(null);

  const apply = async (jobId: string) => {
    setApplying(jobId);
    setFailure(null);
    try {
      await authFetch(API.jobs.apply(jobId), { method: "POST" });
      setAppliedTo(jobId);
      jobs.reload();
    } catch (err) {
      setFailure({ jobId, message: err instanceof Error ? err.message : "Could not apply" });
    } finally {
      setApplying(null);
    }
  };

  const error = jobs.error ?? profile.error;
  const loading = (jobs.loading && !jobs.data) || profile.loading;
  const me = profile.data;

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}><ClipboardList size={32} /> Jobs</h1>
        <p className={styles.subtitle}>Apply, and if your profile is a strong match you are invited to interview right away</p>
      </header>

      {error && <p role="alert" className="text-[var(--accent-danger)]">{error}</p>}
      {loading && !error && <p className="text-[var(--text-secondary)]">Loading jobs...</p>}

      {me && !loading && (
        <div className="flex flex-col gap-6">
          <SurfaceCard
            title="What we compare with each job"
            subtitle="You can apply to a job once, so check this first. Practice interview scores are never used or shared."
            action={<Link to="/profile" className={link}>{me.resume_url ? "Edit profile" : "Upload your resume"}</Link>}
          >
            <p>Skills: {me.skills.join(", ") || "none yet"}</p>
            <p className="mt-1">Experience: {me.experience_years == null ? "not filled in" : `${me.experience_years} years`}</p>
            {!me.resume_url && <p id="resume-needed" className="mt-3 text-[var(--accent-danger)]">Upload your resume on the Profile page before you apply.</p>}
          </SurfaceCard>

          {jobs.data?.length === 0 && <p className="text-[var(--text-secondary)]">No jobs are open right now. Check back later.</p>}

          {jobs.data?.map((job) => (
            <SurfaceCard
              key={job.id}
              title={job.title}
              subtitle={[`${job.experience_level} level`, job.employment_type, job.location].filter(Boolean).join(" · ")}
              action={!job.application && (
                <Button disabled={!me.resume_url || applying !== null} onClick={() => apply(job.id)} aria-label={`Apply to ${job.title}`} aria-describedby={me.resume_url ? undefined : "resume-needed"}>
                  {applying === job.id ? "Applying..." : "Apply"}
                </Button>
              )}
            >
              {job.invited && !job.application && (
                <p className="mb-3 font-bold text-[var(--accent-ocean)]">A recruiter invited you to apply. Your match score still decides who gets an interview.</p>
              )}
              {job.description && <p className="whitespace-pre-line text-[var(--text-primary)]">{job.description}</p>}
              <p className="my-3 text-sm text-[var(--text-secondary)]">Required skills: {job.required_skills.join(", ")}</p>
              {job.application
                ? <Outcome application={job.application} justApplied={appliedTo === job.id} />
                : <p className="text-sm text-[var(--text-secondary)]">If you apply, the recruiter sees your name, email, and match score.</p>}
              {failure?.jobId === job.id && <p role="alert" className="mt-3 text-[var(--accent-danger)]">{failure.message}</p>}
            </SurfaceCard>
          ))}
        </div>
      )}
    </div>
  );
}
