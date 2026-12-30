import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { Button } from "../components/ui/Button/Button";
import { DataTable } from "../components/ui/DataTable/DataTable";
import { Input } from "../components/ui/Input/Input";
import { SurfaceCard } from "../components/ui/SurfaceCard";
import { API } from "../config/api";
import { authFetch } from "../hooks/authFetch";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { JobPost, RecruiterCandidate } from "../types/api";
import { inviteUrl } from "../utils/inviteUrl";
import { RecruiterPage } from "./RecruiterPage";

const json = { "Content-Type": "application/json" };

export default function RecruiterJobPage() {
  usePageMeta("Job | Intervux AI", "Invite people to interview for this job.");
  const { jobId = "" } = useParams<{ jobId: string }>();
  const job = useApi<JobPost>(API.jobPost(jobId));
  const people = useApi<RecruiterCandidate[]>(
    `${API.recruiter.candidates}?limit=100&job_post_id=${encodeURIComponent(jobId)}`
  );
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [link, setLink] = useState<{ name: string; url: string } | null>(null);
  const [copied, setCopied] = useState(false);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setActionError("");
    try {
      await action();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  const showLink = (person: string, path: string) => {
    setLink({ name: person, url: inviteUrl(path) });
    setCopied(false);
  };

  const createLink = async (id: string, person: string) => {
    try {
      const created = await authFetch<{ interview_link: string }>(API.recruiter.inviteLink(id), { method: "POST" });
      showLink(person, created.interview_link);
    } finally {
      // The person is invited even if the link fails; the table offers it again.
      people.reload();
    }
  };

  const invite = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      const invited = await authFetch<{ id: string; name: string }>(API.recruiter.invite, {
        method: "POST",
        headers: json,
        body: JSON.stringify({ name: name.trim(), email: email.trim(), role: job.data?.title, job_post_id: jobId }),
      });
      setName("");
      setEmail("");
      await createLink(invited.id, invited.name);
    });
  };

  const setStatus = (status: JobPost["status"]) =>
    run(async () => {
      await authFetch(API.jobPost(jobId), { method: "PUT", headers: json, body: JSON.stringify({ status }) });
      job.reload();
    });

  const copy = () => {
    if (!link) return;
    void run(async () => {
      if (!navigator.clipboard) throw new Error("Copying is blocked here. Select the link and copy it.");
      await navigator.clipboard.writeText(link.url);
      setCopied(true);
    });
  };

  const nextStep = (row: RecruiterCandidate) => {
    if (row.interview_id) {
      return <Link to={`/recruiter/interviews/${row.interview_id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">View report</Link>;
    }
    if (row.status === "cancelled") return "-";
    if (row.status !== "invited") return "Waiting for the interview";
    const path = row.interview_link;
    return (
      <Button
        size="sm"
        variant="ghost"
        disabled={busy}
        onClick={() => (path ? showLink(row.name, path) : run(() => createLink(row.id, row.name)))}
      >
        {path ? "Show link" : "Create new link"}
      </Button>
    );
  };

  const closed = job.data?.status === "closed" || job.data?.status === "archived";

  return (
    <RecruiterPage title={job.data?.title ?? "Job"} loading={job.loading || people.loading} error={job.error ?? people.error}>
      <SurfaceCard
        title="Job details"
        subtitle={`Status: ${job.data?.status}`}
        action={
          <Button variant="secondary" disabled={busy} onClick={() => setStatus(closed ? "active" : "closed")}>
            {closed ? "Reopen job" : "Close job"}
          </Button>
        }
      >
        <p className="whitespace-pre-line text-[var(--text-primary)]">{job.data?.description || "No description."}</p>
        <p className="mt-3 text-sm text-[var(--text-secondary)]">
          Required skills: {job.data?.required_skills.join(", ") || "none, so questions come from the resume"}
        </p>
      </SurfaceCard>

      {closed ? (
        <p className="text-[var(--text-secondary)]">This job is closed. Reopen it to invite more people.</p>
      ) : (
        <SurfaceCard title="Invite someone to interview" subtitle="Intervux does not email the invite. Copy the link and send it yourself. It works for 7 days.">
          <form onSubmit={invite} className="flex flex-wrap items-end gap-4">
            <Input label="Name" value={name} onChange={(event) => setName(event.target.value)} required />
            <Input label="Email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
            <Button type="submit" disabled={busy}>{busy ? "Working..." : "Create invite link"}</Button>
          </form>
        </SurfaceCard>
      )}

      {actionError && <p role="alert" className="text-[var(--error)]">{actionError}</p>}

      {link && (
        <SurfaceCard title={`Invite link for ${link.name}`}>
          <div className="flex flex-wrap items-end gap-4">
            <Input aria-label="Invite link" className="flex-1" readOnly value={link.url} onFocus={(event) => event.target.select()} />
            <Button variant="secondary" onClick={copy}>{copied ? "Copied" : "Copy link"}</Button>
          </div>
        </SurfaceCard>
      )}

      <DataTable<RecruiterCandidate>
        title="Invited people"
        subtitle="Newest first (up to 100)"
        emptyText="Nobody has been invited to this job yet."
        data={people.data ?? []}
        rowKey={(row) => row.id}
        columns={[
          { key: "name", label: "Name", sortable: true },
          { key: "email", label: "Email", sortable: true },
          { key: "status", label: "Status", sortable: true, render: (row) => row.status.replace("_", " ") },
          { key: "score", label: "Score", sortable: true, render: (row) => row.score?.toFixed(0) ?? "-" },
          { key: "action", label: "Next step", render: nextStep },
        ]}
      />
    </RecruiterPage>
  );
}
