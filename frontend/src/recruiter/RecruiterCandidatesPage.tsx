import { Link } from "react-router-dom";
import { DataTable } from "../components/ui/DataTable/DataTable";
import { API } from "../config/api";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { RecruiterCandidate } from "../types/api";
import { RecruiterPage } from "./RecruiterPage";

export default function RecruiterCandidatesPage() {
  usePageMeta("Candidates | Intervux AI", "Candidates invited to your job posts and their latest interview.");
  const { data, loading, error } = useApi<RecruiterCandidate[]>(`${API.recruiter.candidates}?limit=100`);

  return (
    <RecruiterPage title="Candidate roster" loading={loading} error={error}>
      <DataTable<RecruiterCandidate>
        title="Candidates"
        subtitle="People invited to your job posts, newest first (up to 100)"
        emptyText="No candidates have been invited yet. Open a job to invite someone."
        data={data ?? []}
        rowKey={(row) => row.id}
        columns={[
          {
            key: "name",
            label: "Candidate",
            sortable: true,
            render: (row) => (row.profile_id ? <Link to={`/talent/${row.profile_id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">{row.name}</Link> : row.name),
          },
          { key: "email", label: "Email", sortable: true },
          { key: "role", label: "Role", sortable: true },
          { key: "status", label: "Status", sortable: true },
          { key: "score", label: "Latest score", sortable: true, render: (row) => row.score?.toFixed(0) ?? "-" },
          {
            key: "report",
            label: "Report",
            render: (row) =>
              row.interview_id
                ? <Link to={`/recruiter/interviews/${row.interview_id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">View report</Link>
                : "No interview yet",
          },
        ]}
      />
    </RecruiterPage>
  );
}
