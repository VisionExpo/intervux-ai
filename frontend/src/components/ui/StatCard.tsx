import { memo } from "react";
import { motion } from "framer-motion";
import { ArrowUpRight, ArrowDownRight } from "lucide-react";
import styles from "../../dashboard/DashboardShared.module.css";

interface StatCardProps {
  label: string;
  value: string;
  change: string;
  /** "none" shows the note without a direction. */
  trend?: "up" | "down" | "none";
}

export const StatCard = memo(function StatCard({ label, value, change, trend = "up" }: StatCardProps) {
  const positive = trend === "up";

  return (
    <motion.div 
      whileHover={{ y: -4, scale: 1.02 }}
      className={`${styles.metricTile} group relative overflow-hidden`}
    >
      <div className="absolute inset-0 bg-white/5 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none" />
      <p className={styles.metricLabel}>{label}</p>
      <p className={styles.metricValue}>{value}</p>
      {trend === "none" ? (
        <p className="mt-2 mb-0 text-xs text-[var(--text-secondary)]">{change}</p>
      ) : (
        <p className={positive ? styles.badgeSuccess : styles.badgeWarning}>
          {positive ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
          {change}
        </p>
      )}
    </motion.div>
  );
});
