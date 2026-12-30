import { Link } from "react-router-dom";
import { DataTable } from "../components/ui/DataTable/DataTable";
import { API } from "../config/api";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { RecruiterInterviewListItem } from "../types/api";
import { formatUtcDate } from "../utils/formatUtcDate";
import { RecruiterPage } from "./RecruiterPage";

export default function RecruiterInterviewsPage() {
  usePageMeta("Interviews | Intervux AI", "Finished interviews from candidates you invited.");
  const { data, loading, error } = useApi<RecruiterInterviewListItem[]>(`${API.recruiter.interviews}?limit=100`);

  return (
    <RecruiterPage title="Finished interviews" loading={loading} error={error}>
      <DataTable<RecruiterInterviewListItem>
        title="Interviews"
        subtitle="Scores out of 100, newest first (up to 100)"
        emptyText="No invited candidate has finished an interview yet."
        data={data ?? []}
        rowKey={(row) => row.id}
        columns={[
          { key: "candidate_name", label: "Candidate", sortable: true },
          { key: "role", label: "Role", sortable: true },
          { key: "completed_at", label: "Finished", sortable: true, render: (row) => formatUtcDate(row.completed_at) },
          { key: "overall_score", label: "Overall", sortable: true, render: (row) => row.overall_score.toFixed(0) },
          {
            key: "report",
            label: "Report",
            render: (row) => <Link to={`/recruiter/interviews/${row.id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">View report</Link>,
          },
        ]}
      />
    </RecruiterPage>
  );
}
