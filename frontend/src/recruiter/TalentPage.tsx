import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "../components/ui/Button/Button";
import { DataTable } from "../components/ui/DataTable/DataTable";
import { Input } from "../components/ui/Input/Input";
import { API } from "../config/api";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { TalentSummary } from "../types/api";
import { RecruiterPage } from "./RecruiterPage";

export default function TalentPage() {
  usePageMeta("Find candidates | Intervux AI", "Candidates who chose to be visible to recruiters.");
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  const { data, error, loading } = useApi<TalentSummary[]>(
    `${API.talent.search}?limit=100&search=${encodeURIComponent(search)}`
  );

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSearch(text.trim());
  };

  return (
    <RecruiterPage title="Find candidates" loading={false} error={error}>
      <form role="search" onSubmit={submit} className="flex flex-wrap items-end gap-4">
        <Input label="Name, skill, or education" className="flex-1" value={text} onChange={(event) => setText(event.target.value)} placeholder="python docker" />
        <Button type="submit">Search</Button>
      </form>
      {loading ? <p role="status" className="text-[var(--text-secondary)]">Loading candidates...</p> : (
        <DataTable<TalentSummary>
          title="Candidates"
          subtitle="Only people who chose to be visible to recruiters, recently updated first (up to 100)"
          emptyText={search ? `Nobody visible matches "${search}".` : "No candidate has chosen to be visible to recruiters yet."}
          data={data ?? []}
          rowKey={(row) => row.id}
          columns={[
            { key: "name", label: "Name", sortable: true, render: (row) => <Link to={`/talent/${row.id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">{row.name}</Link> },
            { key: "skills", label: "Skills", render: (row) => row.skills.slice(0, 8).join(", ") + (row.skills.length > 8 ? ` and ${row.skills.length - 8} more` : "") || "-" },
            { key: "experience_years", label: "Years of experience", sortable: true },
            { key: "education", label: "Education", sortable: true },
          ]}
        />
      )}
    </RecruiterPage>
  );
}
