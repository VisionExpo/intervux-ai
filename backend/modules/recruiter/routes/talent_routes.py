"""Recruiters finding candidates, reading their profiles, and inviting them to apply."""

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.security.jwt_service import TokenData
from backend.core.security.rbac import require_recruiter
from backend.core.security.upload_validation import RESUME_ROOT, stored_resume_path
from backend.infrastructure.database.database import get_db
from backend.services.talent_service import (
    get_accessible_profile,
    get_profile_for_recruiter,
    invite_to_apply,
    list_visible_profiles,
)

router = APIRouter()


class TalentSummary(BaseModel):
    id: int
    name: str
    skills: list[str]
    experience_years: int | None
    education: str | None


class TalentInterview(BaseModel):
    id: str
    role: str
    overall_score: float
    completed_at: datetime


class TalentInvite(BaseModel):
    job_post_id: str
    job_title: str
    applied: bool


class TalentProfile(TalentSummary):
    github_url: str | None
    linkedin_url: str | None
    has_resume: bool
    email: str | None
    can_message: bool
    interviews: list[TalentInterview]
    invites: list[TalentInvite]


class ApplyInvite(BaseModel):
    job_post_id: str


@router.get("", response_model=list[TalentSummary])
async def find_candidates(
    search: str | None = None,
    page: int = 1,
    limit: int = 20,
    user: TokenData = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db),
):
    """Candidates who chose to be visible to recruiters."""
    return await list_visible_profiles(db, search, page, limit)


@router.get("/{profile_id}", response_model=TalentProfile)
async def get_profile(
    profile_id: int,
    user: TokenData = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db),
):
    return await get_profile_for_recruiter(db, profile_id, user)


@router.get("/{profile_id}/resume")
async def get_resume(
    profile_id: int,
    user: TokenData = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db),
):
    profile = await get_accessible_profile(db, profile_id, user)
    path = stored_resume_path(RESUME_ROOT, profile.user_id, Path(profile.resume_url or "").name)
    if path is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    return FileResponse(path, filename=path.name)


@router.post("/{profile_id}/invite-to-apply")
async def invite_candidate_to_apply(
    profile_id: int,
    body: ApplyInvite,
    user: TokenData = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db),
):
    """Different from an interview invitation: the candidate still has to apply."""
    await invite_to_apply(db, profile_id, body.job_post_id, user)
    return {"message": "Invited to apply"}
