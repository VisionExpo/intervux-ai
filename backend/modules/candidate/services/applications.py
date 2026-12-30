"""Applying to a job: score the profile, and invite everyone who reaches the pass mark."""

import json

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.candidate_portal import CandidateProfile, Notification
from backend.models.recruiter_dashboard_models import (
    Candidate,
    CandidateStatus,
    JobApplication,
    JobInvite,
    JobPost,
    JobPostStatus,
)
from backend.modules.candidate.services.job_matching import match_job


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


# A job without a pass mark is filled by invitation only and is not shown to candidates.
_TAKES_APPLICATIONS = and_(
    JobPost.status == JobPostStatus.ACTIVE.value, JobPost.pass_mark.is_not(None)
)


async def list_jobs(
    db: AsyncSession, profile_id: int, page: int, limit: int
) -> list[tuple[JobPost, JobApplication | None, str | None, bool]]:
    """Jobs open to applications plus those already applied to, newest first.

    Jobs a recruiter asked this candidate to apply to come before the rest until they do.
    Each comes with the candidate's application, the status of its interview invite, and
    whether a recruiter asked them to apply.
    """
    limit = max(1, min(limit, 100))
    rows = await db.execute(
        select(JobPost, JobApplication, Candidate.status, JobInvite.id.is_not(None))
        .outerjoin(
            JobApplication,
            and_(
                JobApplication.job_post_id == JobPost.id,
                JobApplication.candidate_profile_id == profile_id,
            ),
        )
        .outerjoin(Candidate, Candidate.id == JobApplication.invitation_id)
        .outerjoin(
            JobInvite,
            and_(
                JobInvite.job_post_id == JobPost.id,
                JobInvite.candidate_profile_id == profile_id,
            ),
        )
        .where(or_(_TAKES_APPLICATIONS, JobApplication.id.is_not(None)))
        .order_by(
            and_(JobInvite.id.is_not(None), JobApplication.id.is_(None)).desc(),
            JobPost.created_at.desc(),
            JobPost.id,
        )
        .offset((max(page, 1) - 1) * limit)
        .limit(limit)
    )
    return [tuple(row) for row in rows.all()]


async def apply_to_job(
    db: AsyncSession, job_id: str, profile: CandidateProfile, email: str
) -> JobApplication:
    """Score and save an application. Reaching the pass mark creates the interview invite."""
    job = (
        await db.execute(select(JobPost).where(JobPost.id == job_id, _TAKES_APPLICATIONS))
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="This job is not taking applications."
        )
    if not profile.resume_url:
        raise _conflict("Upload your resume on the Profile page before you apply.")

    applied = await db.execute(
        select(JobApplication.id).where(
            JobApplication.job_post_id == job_id, JobApplication.candidate_profile_id == profile.id
        )
    )
    if applied.first():
        raise _conflict("You have already applied to this job.")

    email = email.strip().lower()
    rows = await db.execute(
        select(Candidate).where(
            Candidate.job_post_id == job_id,
            or_(Candidate.email == email, Candidate.candidate_profile_id == profile.id),
        )
    )
    invitations = rows.scalars().all()
    # Not linked to this account here: sign-up does not prove who owns an email address,
    # and the invite link does.
    if any(
        invitation.candidate_profile_id == profile.id
        and invitation.status != CandidateStatus.CANCELLED.value
        for invitation in invitations
    ):
        raise _conflict("You already have an invitation for this job. See the Interviews page.")
    if any(invitation.status == CandidateStatus.CANCELLED.value for invitation in invitations):
        raise _conflict("The recruiter withdrew your invitation, so you cannot apply to this job.")
    if invitations:
        raise _conflict(
            "The recruiter has already invited you to this job. Use the invite link they sent you."
        )

    match = match_job(
        job.required_skills,
        job.experience_level,
        json.loads(profile.skills) if profile.skills else [],
        profile.experience_years,
    )
    application = JobApplication(
        job_post_id=job_id,
        candidate_profile_id=profile.id,
        email=email,
        score=match.score,
        pass_mark=job.pass_mark,
        matched_skills=match.matched_skills,
        missing_skills=match.missing_skills,
    )
    try:
        if match.score >= job.pass_mark:
            # Already accepted: the candidate asked for this interview by applying.
            invitation = Candidate(
                name=profile.name,
                email=email,
                role=job.title,
                resume_url=profile.resume_url,
                status=CandidateStatus.SCHEDULED.value,
                job_post_id=job_id,
                candidate_profile_id=profile.id,
            )
            db.add(invitation)
            await db.flush()
            application.invitation_id = invitation.id
            db.add(
                Notification(
                    user_id=profile.user_id,
                    type="interview_invite",
                    message=(
                        f"You are invited to interview for {job.title}. "
                        "Open Interviews to take it."
                    ),
                )
            )
        db.add(application)
        await db.commit()
    except IntegrityError as exc:
        # A second click, or the recruiter's own invite, got there first.
        await db.rollback()
        raise _conflict("You have already applied or been invited to this job.") from exc
    return application
