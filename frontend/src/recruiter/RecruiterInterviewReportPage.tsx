import { Link, useParams } from "react-router-dom";
import { StatCard } from "../components/ui/StatCard";
import { SurfaceCard } from "../components/ui/SurfaceCard";
import { API } from "../config/api";
import { useApi } from "../hooks/useApi";
import { usePageMeta } from "../hooks/usePageMeta";
import type { RecruiterInterviewReport } from "../types/api";
import { formatUtcDate } from "../utils/formatUtcDate";
import { RecruiterPage } from "./RecruiterPage";

export default function RecruiterInterviewReportPage() {
  usePageMeta("Interview report | Intervux AI", "Scores, questions, and answers from one interview.");
  const { interviewId } = useParams<{ interviewId: string }>();
  const { data, loading, error } = useApi<RecruiterInterviewReport>(API.recruiter.interview(interviewId ?? ""));

  return (
    <RecruiterPage title={data ? `${data.candidate.name}: ${data.interview.role}` : "Interview report"} loading={loading} error={error}>
      {data && (
        <>
          <p className="m-0 text-sm text-[var(--text-secondary)]">
            {data.candidate.email} · Finished {formatUtcDate(data.interview.completed_at)}
            {data.candidate.profile_id && (
              <> · <Link to={`/talent/${data.candidate.profile_id}`} className="text-[var(--accent-ocean)] font-bold hover:underline">View profile and message</Link></>
            )}
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
            <StatCard label="Overall" value={data.interview.overall_score.toFixed(0)} change="Out of 100" trend="none" />
            <StatCard label="Technical" value={data.interview.technical_score.toFixed(0)} change="Out of 100" trend="none" />
            <StatCard label="Communication" value={data.interview.communication_score.toFixed(0)} change="Out of 100" trend="none" />
            <StatCard label="Problem solving" value={data.interview.problem_solving_score.toFixed(0)} change="Out of 100" trend="none" />
          </div>
          <SurfaceCard title="Questions and answers">
            {data.questions.length === 0 ? <p>No questions were recorded for this interview.</p> : (
              <ol className="list-none p-0 m-0 flex flex-col gap-4">
                {data.questions.map((item, index) => (
                  <li key={item.id} className="bg-[var(--surface-glass-light)] rounded-[var(--radius-md)] p-5 border border-[var(--border-glass)]">
                    <div className="flex justify-between gap-4">
                      <p className="m-0 font-semibold text-[var(--text-primary)]">{index + 1}. {item.question}</p>
                      <span className="shrink-0 font-bold text-[var(--text-primary)]">{item.score.toFixed(1)} / 10</span>
                    </div>
                    <p className="mt-3 mb-0 text-[var(--text-primary)] whitespace-pre-wrap">{item.answer || "No answer recorded."}</p>
                    {item.feedback && <p className="mt-3 mb-0 text-sm text-[var(--text-secondary)]">Feedback: {item.feedback}</p>}
                  </li>
                ))}
              </ol>
            )}
          </SurfaceCard>
        </>
      )}
    </RecruiterPage>
  );
}
