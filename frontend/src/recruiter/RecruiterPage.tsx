import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { DashboardSkeleton } from "../components/ui/DashboardSkeleton";
import { DashboardError } from "../components/ui/FeedbackStates";

interface RecruiterPageProps {
  title: string;
  loading: boolean;
  error: string | null;
  children: ReactNode;
}

/** Heading plus the loading and error states shared by the recruiter pages. */
export function RecruiterPage({ title, loading, error, children }: RecruiterPageProps) {
  if (loading) return <DashboardSkeleton />;
  return (
    <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col gap-6">
      <section className="bg-[var(--surface-glass-heavy)] rounded-[var(--radius-lg)] p-8 border border-[var(--border-glass)] shadow-[var(--shadow-sm)]">
        <p className="text-sm text-[var(--text-secondary)]">Recruiter Workspace</p>
        <h1 className="mt-1 font-heading text-3xl font-bold text-[var(--text-primary)] tracking-tight leading-tight">
          {title}
        </h1>
      </section>
      {error ? <DashboardError message={error} onRetry={() => window.location.reload()} /> : children}
    </motion.div>
  );
}
