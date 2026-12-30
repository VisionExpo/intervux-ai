import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "../components/ui/Button/Button";
import { DataTable } from "../components/ui/DataTable/DataTable";
import { Input } from "../components/ui/Input/Input";
import { SurfaceCard } from "../components/ui/SurfaceCard";
import { API } from "../config/api";
import { authFetch } from "../hooks/authFetch";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { JobPost } from "../types/api";
import { formatUtcDate } from "../utils/formatUtcDate";
import { RecruiterPage } from "./RecruiterPage";

export default function RecruiterJobsPage() {
  usePageMeta("Jobs | Intervux AI", "Create a job, then invite people to interview for it.");
  const navigate = useNavigate();
  const { data, loading, error } = useApi<JobPost[]>(`${API.jobPosts}?limit=100`);
  const [title, setTitle] = useState("");
  const [skills, setSkills] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  const createJob = async (event: FormEvent) => {
    event.preventDefault();
    if (!title.trim()) {
      setFormError("Enter a job title.");
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const job = await authFetch<JobPost>(API.jobPosts, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: title.trim(),
          description: description.trim(),
          required_skills: skills.split(",").map((skill) => skill.trim()).filter(Boolean),
          status: "active",
        }),
      });
      navigate(`/jobs/${job.id}`);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not create the job");
      setSaving(false);
    }
  };

  return (
    <RecruiterPage title="Jobs" loading={loading} error={error}>
      <SurfaceCard title="Create a job" subtitle="You can invite people as soon as the job exists.">
        <form onSubmit={createJob} className="flex flex-col gap-4">
          <Input label="Job title" value={title} onChange={(event) => setTitle(event.target.value)} required />
          <div>
            <Input label="Required skills" value={skills} onChange={(event) => setSkills(event.target.value)} placeholder="Python, PostgreSQL, Docker" />
            <p className="mt-2 text-sm text-[var(--text-secondary)]">
              Separate skills with commas. The interview asks about these. If it has no questions for any of them, it uses the candidate's resume.
            </p>
          </div>
          <label className="flex flex-col gap-2 text-sm font-medium text-[var(--text-secondary)]">
            Description
            <textarea
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              rows={4}
              className="rounded-[var(--radius-md)] bg-black/20 border border-[var(--border-glass)] p-3 text-[var(--text-primary)]"
            />
          </label>
          {formError && <p role="alert" className="text-[var(--error)]">{formError}</p>}
          <div><Button type="submit" disabled={saving}>{saving ? "Creating..." : "Create job"}</Button></div>
        </form>
      </SurfaceCard>

      <DataTable<JobPost>
        title="Your jobs"
        subtitle="Newest first (up to 100)"
        emptyText="No jobs yet. Create one above."
        data={data ?? []}
        rowKey={(row) => row.id}
        columns={[
          { key: "title", label: "Job", sortable: true, render: (row) => <Link to={`/jobs/${row.id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">{row.title}</Link> },
          { key: "required_skills", label: "Skills", render: (row) => row.required_skills.join(", ") || "-" },
          { key: "status", label: "Status", sortable: true },
          { key: "created_at", label: "Created", sortable: true, render: (row) => formatUtcDate(row.created_at) },
        ]}
      />
    </RecruiterPage>
  );
}
