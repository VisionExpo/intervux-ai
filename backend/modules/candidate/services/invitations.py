"""Recruiter invitations: accept one with an account, then take its interview.

Accepting decides whose interview the recruiter receives, so a token must match
exactly, be unexpired, and be accepted only once.
"""

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.candidate_portal import MockInterview
from backend.models.recruiter_dashboard_models import Candidate, CandidateStatus, JobPost


def _invalid() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="This invitation link is invalid, expired, or already used.",
    )


async def get_open_invitation(db: AsyncSession, token: str) -> Candidate:
    """Return the invited candidate for a usable token, or raise 404."""
    result = await db.execute(
        select(Candidate).where(
            Candidate.interview_link == f"/invite/{token}",
            Candidate.interview_link_expires_at > datetime.now(timezone.utc).replace(tzinfo=None),
            Candidate.candidate_profile_id.is_(None),
            Candidate.status != CandidateStatus.CANCELLED.value,
        )
    )
    candidate = result.scalar_one_or_none()
    if candidate is None:
        raise _invalid()
    return candidate


async def accept_invitation(db: AsyncSession, candidate_id: str, profile_id: int) -> None:
    """Link the invitation to an account. The caller commits."""
    # Checked in the write, so two accounts cannot both accept and a cancellation holds.
    result = await db.execute(
        update(Candidate)
        .where(
            Candidate.id == candidate_id,
            Candidate.candidate_profile_id.is_(None),
            Candidate.status != CandidateStatus.CANCELLED.value,
        )
        .values(candidate_profile_id=profile_id, status=CandidateStatus.SCHEDULED.value)
    )
    if result.rowcount != 1:
        raise _invalid()


async def list_open_interviews(db: AsyncSession, profile_id: int) -> list[tuple[Candidate, str]]:
    """Accepted invitations still waiting for their interview, with the job title."""
    finished = select(MockInterview.invitation_id).where(
        MockInterview.candidate_id == profile_id,
        MockInterview.invitation_id.is_not(None),
        MockInterview.status == "completed",
    )
    rows = await db.execute(
        select(Candidate, JobPost.title)
        .outerjoin(JobPost, JobPost.id == Candidate.job_post_id)
        .where(
            Candidate.candidate_profile_id == profile_id,
            Candidate.status != CandidateStatus.CANCELLED.value,
            Candidate.id.not_in(finished),
        )
        .order_by(Candidate.created_at.desc())
    )
    return [(invitation, title or invitation.role) for invitation, title in rows.all()]


async def start_direct_interview(
    db: AsyncSession, invitation_id: str, profile_id: int
) -> MockInterview:
    """Create the interview for an accepted invitation. The caller commits.

    One finished interview per invitation. An unfinished one is handed back rather
    than duplicated; an abandoned one (lost connection) may be started again.
    """
    # The row lock keeps two requests from each creating an interview.
    invitation = (
        await db.execute(
            select(Candidate)
            .where(
                Candidate.id == invitation_id,
                Candidate.candidate_profile_id == profile_id,
                Candidate.status != CandidateStatus.CANCELLED.value,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if invitation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")

    previous = (
        (await db.execute(select(MockInterview).where(MockInterview.invitation_id == invitation_id)))
        .scalars()
        .all()
    )
    for interview in previous:
        if interview.status == "completed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You have already finished this interview.",
            )
        if interview.status == "in_progress":
            return interview

    interview = MockInterview(
        candidate_id=profile_id,
        invitation_id=invitation_id,
        session_id=f"mock-{uuid.uuid4().hex}",
        status="in_progress",
        interview_number=len(previous) + 1,
    )
    db.add(interview)
    invitation.status = CandidateStatus.IN_PROGRESS.value
    await db.flush()
    return interview
