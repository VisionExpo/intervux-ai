import { Input } from "../components/ui/Input/Input";
import type { Selection } from "./selection";

const LEVELS = [
  ["entry", "Entry (no experience needed)"],
  ["junior", "Junior (1 year)"],
  ["mid", "Mid (3 years)"],
  ["senior", "Senior (5 years)"],
  ["lead", "Lead (8 years)"],
  ["executive", "Executive (10 years)"],
];

/** What applicants are scored on, and the score that earns an interview invite. */
export function SelectionFields({ value, onChange }: { value: Selection; onChange: (value: Selection) => void }) {
  return (
    <>
      <div>
        <Input label="Required skills" aria-describedby="required-skills-help" value={value.skills} onChange={(event) => onChange({ ...value, skills: event.target.value })} placeholder="Python, PostgreSQL, Docker" />
        <p id="required-skills-help" className="mt-2 text-sm text-[var(--text-secondary)]">
          Separate skills with commas. The interview asks about these. If it has no questions for any of them, it uses the candidate's resume.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex flex-col gap-2 text-sm font-medium text-[var(--text-secondary)]">
          Experience level
          <select
            value={value.level}
            onChange={(event) => onChange({ ...value, level: event.target.value })}
            className="rounded-[var(--radius-md)] bg-[var(--bg-ocean-elevated)] border border-[var(--border-glass)] p-3 text-[var(--text-primary)]"
          >
            {LEVELS.map(([level, label]) => <option key={level} value={level}>{label}</option>)}
          </select>
        </label>
        <Input label="Pass mark" type="number" min={0} max={100} step={1} value={value.passMark} onChange={(event) => onChange({ ...value, passMark: event.target.value })} />
      </div>
      <p className="text-sm text-[var(--text-secondary)]">
        Candidates can apply to this job in the app. Their score is out of 100: 80 for the required skills and 20 for years of
        experience. Anyone who reaches the pass mark is invited to interview automatically. Leave the pass mark empty to
        hide the job from candidates and only invite people yourself.
      </p>
    </>
  );
}
