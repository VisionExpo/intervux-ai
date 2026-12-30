"""Score how well a candidate's profile fits a job.

The score is worked out from fixed rules, not by a language model, so the same
profile always gets the same score, the reasons can be shown, and text hidden in a
resume cannot talk its way past the pass mark. Practice interviews are never used.
"""

import re
from dataclasses import dataclass

from backend.models.recruiter_dashboard_models import ExperienceLevel

SKILLS_WEIGHT = 80
EXPERIENCE_WEIGHT = 20

# Years that count as a full match for each level.
YEARS_FOR_LEVEL = {
    ExperienceLevel.ENTRY.value: 0,
    ExperienceLevel.JUNIOR.value: 1,
    ExperienceLevel.MID.value: 3,
    ExperienceLevel.SENIOR.value: 5,
    ExperienceLevel.LEAD.value: 8,
    ExperienceLevel.EXECUTIVE.value: 10,
}

# Other ways people write the same skill.
SAME_SKILL = {
    "amazon web services": "aws",
    "golang": "go",
    "google cloud platform": "gcp",
    "google cloud": "gcp",
    "js": "javascript",
    "k8s": "kubernetes",
    "machine learning": "ml",
    "postgres": "postgresql",
    "ts": "typescript",
}


@dataclass(frozen=True)
class JobMatch:
    score: int
    matched_skills: list[str]
    missing_skills: list[str]


def _words(skill: str) -> frozenset[str]:
    text = re.sub(r"(?<=\w)[. ]?js\b", "", skill.lower())  # React.js, ReactJS, React
    text = " ".join(re.findall(r"[^\W_]+[+#]*", text))  # keeps C++ and C# apart from C
    for other, name in SAME_SKILL.items():
        text = re.sub(rf"(?<!\S){other}(?!\S)", name, text)
    return frozenset(text.split())


def usable_skills(skills: list | None) -> list[str]:
    """The skills that can be compared, without blanks and repeats."""
    unique: dict[frozenset[str], str] = {}
    for skill in skills or []:
        if isinstance(skill, str) and _words(skill):
            unique.setdefault(_words(skill), skill.strip())
    return list(unique.values())


def match_job(
    required_skills: list | None,
    experience_level: str | None,
    skills: list | None,
    experience_years: int | None,
) -> JobMatch:
    """Score 0-100: 80 points for the required skills, 20 for years of experience."""
    required = usable_skills(required_skills)
    known = [_words(skill) for skill in usable_skills(skills)]
    # "Python 3" covers a job asking for "Python", but "Java" does not cover "JavaScript".
    matched = [skill for skill in required if any(_words(skill) <= have for have in known)]

    skill_share = len(matched) / len(required) if required else 0
    years_wanted = YEARS_FOR_LEVEL.get(experience_level or "", 0)
    experience_share = (
        min(1, max(0, experience_years or 0) / years_wanted) if years_wanted else 1
    )
    return JobMatch(
        # Rounded down, so nobody is shown a pass they did not reach.
        score=int(SKILLS_WEIGHT * skill_share + EXPERIENCE_WEIGHT * experience_share + 1e-9),
        matched_skills=matched,
        missing_skills=[skill for skill in required if skill not in matched],
    )
