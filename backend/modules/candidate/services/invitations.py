"""Recruiter invitations: look up a token and tie it to a candidate account.

The link made here is what lets a recruiter see an account's interviews, so a
token must match exactly, be unexpired, and be accepted only once.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.recruiter_dashboard_models import Candidate, CandidateStatus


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
        )
    )
    candidate = result.scalar_one_or_none()
    if candidate is None:
        raise _invalid()
    return candidate


async def accept_invitation(db: AsyncSession, candidate_id: str, profile_id: int) -> None:
    """Link the invitation to an account. The caller commits."""
    # The IS NULL check is in the write so two accounts cannot both accept.
    result = await db.execute(
        update(Candidate)
        .where(Candidate.id == candidate_id, Candidate.candidate_profile_id.is_(None))
        .values(candidate_profile_id=profile_id, status=CandidateStatus.SCHEDULED.value)
    )
    if result.rowcount != 1:
        raise _invalid()
