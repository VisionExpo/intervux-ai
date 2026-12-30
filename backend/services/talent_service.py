"""Recruiters finding candidates, reading their profiles, and inviting them to apply.

A recruiter may open a profile when the candidate chose to be visible, or after the
candidate finished an interview for one of the recruiter's jobs. Practice interviews,
and the scores that come from them, never appear here.
"""

import json
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.security.jwt_service import Role, TokenData
from backend.infrastructure.database.database import User
from backend.models.candidate_portal import CandidateProfile, Notification
from backend.models.recruiter_dashboard_models import (
    Candidate,
    Interview,
    JobApplication,
    JobInvite,
    JobPost,
    JobPostStatus,
)


def _finished_interviews(user: TokenData):
    """Finished interviews this user may see: a recruiter's own jobs, or all for admins."""
    query = (
        select(Interview)
        .join(Candidate, Candidate.id == Interview.candidate_id)
        .where(Interview.completed_at.is_not(None))
    )
    if user.role != Role.ADMIN:
        query = query.join(JobPost, JobPost.id == Candidate.job_post_id).where(
            JobPost.recruiter_id == user.user_id
        )
    return query


async def has_interviewed(db: AsyncSession, profile_id: int, user: TokenData) -> bool:
    row = await db.execute(
        _finished_interviews(user).where(Candidate.candidate_profile_id == profile_id).limit(1)
    )
    return row.first() is not None


async def get_accessible_profile(
    db: AsyncSession, profile_id: int, user: TokenData
) -> CandidateProfile:
    """The profile, or 404 whether it is missing or just not open to this user."""
    profile = await db.get(CandidateProfile, profile_id)
    if profile is not None and (
        profile.visible_to_recruiters
        or user.role == Role.ADMIN
        or await has_interviewed(db, profile_id, user)
    ):
        return profile
    raise HTTPException(status_code=404, detail="Candidate not found")


def _skills(profile: CandidateProfile) -> list[str]:
    return json.loads(profile.skills) if profile.skills else []


def _web_link(url: str | None) -> str | None:
    """Candidates type these, so only a web address may become a link."""
    url = (url or "").strip()
    if url and "://" not in url:
        url = f"https://{url}"
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    return url if parts.scheme in ("http", "https") and parts.netloc else None


async def list_visible_profiles(
    db: AsyncSession, search: str | None, page: int, limit: int
) -> list[dict]:
    """Candidates who chose to be visible, recently updated first."""
    limit = max(1, min(limit, 100))
    query = select(CandidateProfile).where(CandidateProfile.visible_to_recruiters.is_(True))
    # Every word has to match somewhere, so "python berlin" narrows the list.
    for word in (search or "").split():
        # Skills are stored as JSON, which escapes non-ASCII letters.
        in_json = json.dumps(word)[1:-1]
        query = query.where(
            or_(
                CandidateProfile.name.icontains(word, autoescape=True),
                CandidateProfile.skills.icontains(in_json, autoescape=True),
                CandidateProfile.education.icontains(word, autoescape=True),
            )
        )
    rows = await db.execute(
        query.order_by(CandidateProfile.updated_at.desc(), CandidateProfile.id)
        .offset((max(page, 1) - 1) * limit)
        .limit(limit)
    )
    return [
        {
            "id": profile.id,
            "name": profile.name,
            "skills": _skills(profile),
            "experience_years": profile.experience_years,
            "education": profile.education,
        }
        for profile in rows.scalars()
    ]


async def get_profile_for_recruiter(db: AsyncSession, profile_id: int, user: TokenData) -> dict:
    profile = await get_accessible_profile(db, profile_id, user)
    interviews = (
        await db.execute(
            _finished_interviews(user)
            .add_columns(Candidate.email)
            .where(Candidate.candidate_profile_id == profile_id)
            .order_by(Interview.completed_at.desc())
        )
    ).all()
    invites = select(JobInvite, JobPost.title, JobApplication.id).join(
        JobPost, JobPost.id == JobInvite.job_post_id
    ).outerjoin(
        JobApplication,
        (JobApplication.job_post_id == JobInvite.job_post_id)
        & (JobApplication.candidate_profile_id == JobInvite.candidate_profile_id),
    ).where(JobInvite.candidate_profile_id == profile_id).order_by(JobInvite.created_at.desc())
    if user.role != Role.ADMIN:
        invites = invites.where(JobPost.recruiter_id == user.user_id)
    return {
        "id": profile.id,
        "name": profile.name,
        "skills": _skills(profile),
        "experience_years": profile.experience_years,
        "education": profile.education,
        "github_url": _web_link(profile.github_url),
        "linkedin_url": _web_link(profile.linkedin_url),
        "has_resume": bool(profile.resume_url),
        # The address the recruiter already holds from the interview, never one from browsing.
        "email": interviews[0].email if interviews else None,
        "can_message": bool(interviews),
        "interviews": [
            {
                "id": interview.id,
                "role": interview.role,
                "overall_score": interview.overall_score or 0.0,
                "completed_at": interview.completed_at,
            }
            for interview, _email in interviews
        ],
        "invites": [
            {"job_post_id": invite.job_post_id, "job_title": title, "applied": applied is not None}
            for invite, title, applied in (await db.execute(invites)).all()
        ],
    }


async def invite_to_apply(
    db: AsyncSession, profile_id: int, job_post_id: str, user: TokenData
) -> None:
    """Ask a candidate to apply to a job. They still apply and are scored like anyone else."""
    profile = await get_accessible_profile(db, profile_id, user)
    job = await db.get(JobPost, job_post_id)
    if job is None or (user.role != Role.ADMIN and job.recruiter_id != user.user_id):
        raise HTTPException(status_code=404, detail="Job post not found")
    if job.status != JobPostStatus.ACTIVE.value or job.pass_mark is None:
        raise HTTPException(
            status_code=409,
            detail="This job is not taking applications. It must be active and have a pass mark.",
        )

    applied = await db.execute(
        select(JobApplication.id).where(
            JobApplication.job_post_id == job_post_id,
            JobApplication.candidate_profile_id == profile_id,
        )
    )
    if applied.first():
        raise HTTPException(status_code=409, detail=f"{profile.name} has already applied to this job.")

    # Someone with an interview invitation is refused when they apply, so do not ask them to.
    same_person = Candidate.candidate_profile_id == profile_id
    account_id = profile.user_id.rpartition("-")[2]
    if profile.user_id == f"candidate-{account_id}" and account_id.isdecimal():
        email = await db.scalar(select(User.email).where(User.id == int(account_id)))
        if email:
            same_person = or_(same_person, Candidate.email == email.strip().lower())
    invited = await db.execute(
        select(Candidate.id).where(Candidate.job_post_id == job_post_id, same_person)
    )
    if invited.first():
        raise HTTPException(
            status_code=409,
            detail=f"{profile.name} already has an interview invitation for this job.",
        )

    name = profile.name
    db.add(JobInvite(job_post_id=job_post_id, candidate_profile_id=profile_id))
    db.add(
        Notification(
            user_id=profile.user_id,
            type="job_invite",
            message=f"{user.name or 'A recruiter'} invited you to apply for {job.title}.",
        )
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=409, detail=f"You have already invited {name} to apply to this job."
        ) from exc
