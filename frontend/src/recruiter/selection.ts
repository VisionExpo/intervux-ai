import type { JobPost } from "../types/api";

export interface Selection {
  skills: string;
  level: string;
  passMark: string;
}

export const selectionOf = (job: JobPost): Selection => ({
  skills: job.required_skills.join(", "),
  level: job.experience_level,
  passMark: job.pass_mark?.toString() ?? "",
});

/** The part of a job post request that decides who is selected. */
export const selectionBody = ({ skills, level, passMark }: Selection) => ({
  required_skills: skills.split(",").map((skill) => skill.trim()).filter(Boolean),
  experience_level: level,
  pass_mark: passMark.trim() === "" ? null : Number(passMark),
});
