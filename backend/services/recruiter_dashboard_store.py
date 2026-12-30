from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.recruiter_dashboard import (
    CandidateComparisonRow,
    CandidateCreate,
    CandidateInterviewReport,
    InterviewListItem,
    InterviewSummary,
    JobPost,
    JobPostCreate,
    JobPostUpdate,
    QuestionBreakdown,
    ReplayEvaluation,
    ReplaySegment,
    SkillAnalytics,
)
from backend.models.recruiter_dashboard_models import (
    Candidate,
    Interview,
    InterviewQuestion,
    InterviewReplaySegment,
    JobPost as JobPostModel,
    JobPostStatus,
    CandidateStatus,
    ExperienceLevel,
)
from backend.core.security.rbac import can_access_interview


async def list_interviews(
    db: AsyncSession, page: int = 1, limit: int = 20, recruiter_id: str | None = None
) -> list[InterviewListItem]:
    """Finished interviews, newest first (recruiter_id None: every recruiter's)."""
    safe_limit = max(1, min(limit, 100))
    query = (
        select(Interview, Candidate.name)
        .join(Candidate, Candidate.id == Interview.candidate_id)
        .where(Interview.completed_at.is_not(None))
    )
    if recruiter_id is not None:
        query = query.join(JobPostModel, Candidate.job_post_id == JobPostModel.id).where(
            JobPostModel.recruiter_id == recruiter_id
        )
    query = (
        query.order_by(Interview.completed_at.desc(), Interview.id)
        .offset((max(page, 1) - 1) * safe_limit)
        .limit(safe_limit)
    )
    return [
        InterviewListItem(
            id=interview.id,
            candidate_id=interview.candidate_id,
            candidate_name=name,
            role=interview.role,
            overall_score=interview.overall_score or 0.0,
            technical_score=interview.technical_score or 0.0,
            communication_score=interview.communication_score or 0.0,
            problem_solving_score=interview.problem_solving_score or 0.0,
            started_at=interview.started_at or interview.completed_at,
            completed_at=interview.completed_at,
        )
        for interview, name in (await db.execute(query)).all()
    ]


async def list_candidates(
    db: AsyncSession,
    page: int = 1,
    limit: int = 20,
    role: str | None = None,
    search: str | None = None,
    recruiter_id: str | None = None,
    job_post_id: str | None = None,
) -> list[dict]:
    safe_page = max(page, 1)
    safe_limit = max(1, min(limit, 100))
    offset = (safe_page - 1) * safe_limit

    query = select(Candidate)

    if recruiter_id is not None:
        query = query.join(JobPostModel, Candidate.job_post_id == JobPostModel.id).filter(
            JobPostModel.recruiter_id == recruiter_id
        )

    if job_post_id:
        query = query.filter(Candidate.job_post_id == job_post_id)

    if role:
        query = query.filter(Candidate.role == role)

    if search:
        like_pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Candidate.name.ilike(like_pattern),
                Candidate.email.ilike(like_pattern),
                Candidate.role.ilike(like_pattern)
            )
        )

    query = query.order_by(Candidate.created_at.desc()).offset(offset).limit(safe_limit)
    res = await db.execute(query)
    candidates = res.scalars().all()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # Oldest first, so the latest interview is the one kept per candidate.
    latest = {
        row.candidate_id: row
        for row in await db.execute(
            select(Interview.candidate_id, Interview.id, Interview.overall_score)
            .where(Interview.candidate_id.in_([candidate.id for candidate in candidates]))
            .order_by(Interview.completed_at.asc().nulls_first())
        )
    }

    return [
        {
            "id": candidate.id,
            "name": candidate.name,
            "email": candidate.email,
            "role": candidate.role,
            "resume_url": candidate.resume_url or "",
            "created_at": candidate.created_at,
            "status": candidate.status,
            "job_post_id": candidate.job_post_id,
            # Only a link that still works: not yet accepted, and not expired.
            "interview_link": candidate.interview_link
            if candidate.candidate_profile_id is None
            and candidate.interview_link_expires_at
            and candidate.interview_link_expires_at > now
            else None,
            "interview_id": latest[candidate.id].id if candidate.id in latest else None,
            "score": latest[candidate.id].overall_score if candidate.id in latest else None,
        }
        for candidate in candidates
    ]


async def get_candidates(
    db: AsyncSession,
    page: int = 1,
    limit: int = 20,
    role: str | None = None,
    search: str | None = None,
    recruiter_id: str | None = None,
) -> list[dict]:
    return await list_candidates(
        db, page=page, limit=limit, role=role, search=search, recruiter_id=recruiter_id
    )


async def ensure_interview_access(db: AsyncSession, interview_id: str, user) -> None:
    """Raise 404 unless the user is an admin or owns the assigned job post."""
    if user.role == "admin":
        return

    assignment_res = await db.execute(
        select(JobPostModel.recruiter_id)
        .select_from(Interview)
        .join(Candidate, Candidate.id == Interview.candidate_id)
        .join(JobPostModel, Candidate.job_post_id == JobPostModel.id)
        .where(Interview.id == interview_id)
    )
    recruiter_id = assignment_res.scalar_one_or_none()
    if not can_access_interview(user.role, recruiter_id or "", user.user_id):
        raise HTTPException(status_code=404, detail="Interview not found")


def _is_admin(user) -> bool:
    return getattr(user, "role", None) == "admin"


def _owns_job(user, job: JobPostModel | None) -> bool:
    """Admins see every job post; recruiters only their own."""
    if job is None:
        return False
    if _is_admin(user):
        return True
    return bool(job.recruiter_id) and job.recruiter_id == user.user_id


async def _get_owned_job(db: AsyncSession, job_post_id: str, user) -> JobPostModel | None:
    """Load a job post the user may act on; None when missing or not theirs (callers 404)."""
    res = await db.execute(select(JobPostModel).filter(JobPostModel.id == job_post_id))
    job = res.scalar_one_or_none()
    return job if _owns_job(user, job) else None


async def _get_owned_candidate(db: AsyncSession, candidate_id: str, user) -> Candidate | None:
    """Load a candidate whose job post the user owns; None when missing or not theirs."""
    res = await db.execute(select(Candidate).filter(Candidate.id == candidate_id))
    candidate = res.scalar_one_or_none()
    if candidate is None:
        return None
    if _is_admin(user):
        return candidate
    if not candidate.job_post_id:
        return None
    job_res = await db.execute(select(JobPostModel).filter(JobPostModel.id == candidate.job_post_id))
    return candidate if _owns_job(user, job_res.scalar_one_or_none()) else None


async def get_interview_report(
    db: AsyncSession, interview_id: str, user=None
) -> CandidateInterviewReport:
    if user is not None:
        await ensure_interview_access(db, interview_id, user)
    # Intentionally ignoring types on scalar mapping due to dynamic structure
    interview_res = await db.execute(select(Interview).filter(Interview.id == interview_id))
    interview: Optional[Interview] = interview_res.scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    candidate_res = await db.execute(select(Candidate).filter(Candidate.id == interview.candidate_id))
    candidate: Optional[Candidate] = candidate_res.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    questions_res = await db.execute(
        select(InterviewQuestion)
        .filter(InterviewQuestion.interview_id == interview_id)
        .order_by(InterviewQuestion.id.asc())
    )
    questions = questions_res.scalars().all()
    
    replay_res = await db.execute(
        select(InterviewReplaySegment)
        .filter(InterviewReplaySegment.interview_id == interview_id)
        .order_by(InterviewReplaySegment.created_at.asc())
    )
    replay_segments = replay_res.scalars().all()

    return CandidateInterviewReport(
        candidate={
            "id": candidate.id,
            "name": candidate.name,
            "email": candidate.email,
            "role": candidate.role,
            "resume_url": candidate.resume_url or "",
            "created_at": candidate.created_at,
            "status": candidate.status,
        },
        interview=InterviewSummary(
            id=interview.id,
            candidate_id=interview.candidate_id,
            role=interview.role,
            overall_score=interview.overall_score or 0.0,
            technical_score=interview.technical_score or 0.0,
            communication_score=interview.communication_score or 0.0,
            problem_solving_score=interview.problem_solving_score or 0.0,
            started_at=interview.started_at or candidate.created_at,
            completed_at=interview.completed_at or interview.started_at or candidate.created_at,
        ),
        questions=[
            QuestionBreakdown(
                id=question.id,
                interview_id=question.interview_id,
                question=question.question,
                answer=question.answer or "",
                score=question.score or 0.0,
                feedback=question.feedback or "",
            )
            for question in questions
        ],
        replay_segments=[
            ReplaySegment(
                question=segment.question,
                candidate_audio=segment.audio_url or "",
                transcript=segment.transcript or "",
                evaluation=ReplayEvaluation(
                    technical=segment.score or 0.0,
                    clarity=segment.score or 0.0,
                    reasoning=segment.score or 0.0,
                ),
            )
            for segment in replay_segments
        ],
    )


async def get_interview(db: AsyncSession, interview_id: str) -> Interview | None:
    res = await db.execute(select(Interview).filter(Interview.id == interview_id))
    return res.scalar_one_or_none()


async def get_skill_analytics(db: AsyncSession, interview_id: str, user=None) -> SkillAnalytics:
    if user is not None:
        await ensure_interview_access(db, interview_id, user)
    interview = await get_interview(db, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    res = await db.execute(
        select(
            func.avg(InterviewQuestion.score).label("avg_score"),
            func.count(InterviewQuestion.id).label("questions"),
            func.max(InterviewQuestion.score).label("best_score"),
            func.min(InterviewQuestion.score).label("lowest_score"),
        )
        .filter(InterviewQuestion.interview_id == interview_id)
    )
    analytics = res.first()

    avg_score = float(analytics.avg_score) if analytics and analytics.avg_score is not None else 0.0
    question_count = int(analytics.questions) if analytics else 0
    best_score = float(analytics.best_score) if analytics and analytics.best_score is not None else 0.0
    lowest_score = float(analytics.lowest_score) if analytics and analytics.lowest_score is not None else 0.0

    return SkillAnalytics(
        interview_id=interview_id,
        skills={
            "avg_score": avg_score,
            "questions": float(question_count),
            "best_question": best_score,
            "lowest_question": lowest_score,
            "technical": interview.technical_score or 0.0,
            "communication": interview.communication_score or 0.0,
            "problem_solving": interview.problem_solving_score or 0.0,
            "overall": interview.overall_score or 0.0,
        },
    )


async def get_interview_analytics(db: AsyncSession, interview_id: str) -> SkillAnalytics:
    return await get_skill_analytics(db, interview_id)


async def compare_candidates(db: AsyncSession, recruiter_id: str | None = None) -> list[CandidateComparisonRow]:
    query = select(
        Candidate.id.label("candidate_id"),
        Candidate.name.label("candidate_name"),
        Interview.technical_score.label("technical"),
        Interview.communication_score.label("communication"),
        Interview.overall_score.label("overall"),
    ).join(Interview, Candidate.id == Interview.candidate_id).order_by(
        Interview.completed_at.asc().nulls_first()
    )
    if recruiter_id is not None:
        query = query.join(JobPostModel, Candidate.job_post_id == JobPostModel.id).filter(
            JobPostModel.recruiter_id == recruiter_id
        )
    res = await db.execute(query)
    # One row per candidate: the latest interview, best score first.
    latest = {row.candidate_id: row for row in res}
    rows = sorted(latest.values(), key=lambda row: row.overall or 0.0, reverse=True)

    return [
        CandidateComparisonRow(
            candidate_id=row.candidate_id,
            candidate_name=row.candidate_name,
            technical=row.technical or 0.0,
            communication=row.communication or 0.0,
            overall=row.overall or 0.0,
        )
        for row in rows
    ]


# =========================================================
# Job Post Functions
# =========================================================


async def create_job_post(
    db: AsyncSession,
    job_data: JobPostCreate,
    created_by: str | None = None,
) -> JobPost:
    """Create a new job post with skills included in JSON."""
    db_job = JobPostModel(
        title=job_data.title,
        description=job_data.description,
        required_skills=job_data.required_skills,
        experience_level=job_data.experience_level,
        salary_range_min=job_data.salary_range_min,
        salary_range_max=job_data.salary_range_max,
        employment_type=job_data.employment_type,
        location=job_data.location,
        interview_focus_areas=job_data.interview_focus_areas,
        evaluation_weights=job_data.evaluation_weights,
        status=job_data.status,
        ai_interview_enabled="true" if job_data.ai_interview_enabled else "false",
        interview_limit=job_data.interview_limit,
        recruiter_id=created_by,
    )
    db.add(db_job)
    await db.commit()
    await db.refresh(db_job)

    return JobPost(
        id=db_job.id,
        recruiter_id=db_job.recruiter_id,
        title=db_job.title,
        description=db_job.description,
        required_skills=db_job.required_skills or [],
        experience_level=db_job.experience_level,
        salary_range_min=db_job.salary_range_min,
        salary_range_max=db_job.salary_range_max,
        employment_type=db_job.employment_type or "full-time",
        location=db_job.location,
        interview_focus_areas=db_job.interview_focus_areas or [],
        evaluation_weights=db_job.evaluation_weights or {},
        status=db_job.status,
        created_at=db_job.created_at,
        updated_at=db_job.updated_at,
        ai_interview_enabled=db_job.ai_interview_enabled == "true" if isinstance(db_job.ai_interview_enabled, str) else db_job.ai_interview_enabled,
        interview_limit=db_job.interview_limit,
    )


async def list_job_posts(
    db: AsyncSession,
    page: int = 1,
    limit: int = 20,
    status: str | None = None,
    *,
    user,
) -> list[JobPost]:
    """List job posts visible to the user (admins: all; recruiters: their own)."""
    safe_page = max(page, 1)
    safe_limit = max(1, min(limit, 100))
    offset = (safe_page - 1) * safe_limit

    query = select(JobPostModel)

    if not _is_admin(user):
        query = query.filter(JobPostModel.recruiter_id == user.user_id)

    if status:
        query = query.filter(JobPostModel.status == status)

    query = query.order_by(JobPostModel.created_at.desc()).offset(offset).limit(safe_limit)
    res = await db.execute(query)
    job_posts = res.scalars().all()

    result = []
    for job in job_posts:
        result.append(
            JobPost(
                id=job.id,
                recruiter_id=job.recruiter_id,
                title=job.title,
                description=job.description,
                required_skills=job.required_skills or [],
                experience_level=job.experience_level,
                salary_range_min=job.salary_range_min,
                salary_range_max=job.salary_range_max,
                employment_type=job.employment_type or "full-time",
                location=job.location,
                interview_focus_areas=job.interview_focus_areas or [],
                evaluation_weights=job.evaluation_weights or {},
                status=job.status,
                created_at=job.created_at,
                updated_at=job.updated_at,
                ai_interview_enabled=job.ai_interview_enabled == "true" if isinstance(job.ai_interview_enabled, str) else bool(job.ai_interview_enabled),
                interview_limit=job.interview_limit,
            )
        )

    return result


async def get_job_post(db: AsyncSession, job_post_id: str, *, user) -> JobPost | None:
    """Get a single job post by ID (None if missing or not owned by the user)."""
    job = await _get_owned_job(db, job_post_id, user)
    
    if not job:
        return None

    return JobPost(
        id=job.id,
        recruiter_id=job.recruiter_id,
        title=job.title,
        description=job.description,
        required_skills=job.required_skills or [],
        experience_level=job.experience_level,
        salary_range_min=job.salary_range_min,
        salary_range_max=job.salary_range_max,
        employment_type=job.employment_type or "full-time",
        location=job.location,
        interview_focus_areas=job.interview_focus_areas or [],
        evaluation_weights=job.evaluation_weights or {},
        status=job.status,
        created_at=job.created_at,
        updated_at=job.updated_at,
        ai_interview_enabled=job.ai_interview_enabled == "true" if isinstance(job.ai_interview_enabled, str) else bool(job.ai_interview_enabled),
        interview_limit=job.interview_limit,
    )


async def update_job_post(
    db: AsyncSession,
    job_post_id: str,
    job_data: JobPostUpdate,
    *,
    user,
) -> JobPost | None:
    """Update an existing job post (None if missing or not owned by the user)."""
    job = await _get_owned_job(db, job_post_id, user)
    if not job:
        return None

    # Update fields
    if job_data.title is not None:
        job.title = job_data.title
    if job_data.description is not None:
        job.description = job_data.description
    if job_data.required_skills is not None:
        job.required_skills = job_data.required_skills
    if job_data.experience_level is not None:
        job.experience_level = job_data.experience_level
    if job_data.salary_range_min is not None:
        job.salary_range_min = job_data.salary_range_min
    if job_data.salary_range_max is not None:
        job.salary_range_max = job_data.salary_range_max
    if job_data.employment_type is not None:
        job.employment_type = job_data.employment_type
    if job_data.location is not None:
        job.location = job_data.location
    if job_data.interview_focus_areas is not None:
        job.interview_focus_areas = job_data.interview_focus_areas
    if job_data.evaluation_weights is not None:
        job.evaluation_weights = job_data.evaluation_weights
    if job_data.status is not None:
        job.status = job_data.status
    if job_data.ai_interview_enabled is not None:
        job.ai_interview_enabled = "true" if job_data.ai_interview_enabled else "false"
    if job_data.interview_limit is not None:
        job.interview_limit = job_data.interview_limit

    await db.commit()
    await db.refresh(job)

    return JobPost(
        id=job.id,
        recruiter_id=job.recruiter_id,
        title=job.title,
        description=job.description,
        required_skills=job.required_skills or [],
        experience_level=job.experience_level,
        salary_range_min=job.salary_range_min,
        salary_range_max=job.salary_range_max,
        employment_type=job.employment_type or "full-time",
        location=job.location,
        interview_focus_areas=job.interview_focus_areas or [],
        evaluation_weights=job.evaluation_weights or {},
        status=job.status,
        created_at=job.created_at,
        updated_at=job.updated_at,
        ai_interview_enabled=job.ai_interview_enabled == "true" if isinstance(job.ai_interview_enabled, str) else bool(job.ai_interview_enabled),
        interview_limit=job.interview_limit,
    )


async def delete_job_post(db: AsyncSession, job_post_id: str, *, user) -> bool:
    """Delete a job post (False if missing or not owned by the user)."""
    job = await _get_owned_job(db, job_post_id, user)
    if not job:
        return False

    await db.delete(job)
    await db.commit()

    return True


async def generate_interview_link(
    db: AsyncSession, candidate_id: str, expires_in_days: int = 7, *, user
) -> tuple[str, datetime]:
    """Generate an expiring interview link for a candidate the user owns."""
    if not 1 <= expires_in_days <= 30:
        raise HTTPException(status_code=422, detail="expires_days must be between 1 and 30")
    candidate = await _get_owned_candidate(db, candidate_id, user)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Generate unique token
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=expires_in_days)

    interview_link = f"/invite/{token}" # Tokenized landing page
    candidate.interview_link = interview_link
    candidate.interview_link_expires_at = expires_at

    await db.commit()

    return interview_link, expires_at


async def invite_candidate(
    db: AsyncSession,
    candidate_data: CandidateCreate,
    *,
    user,
) -> Candidate:
    """Invite a candidate, optionally to a job post the user owns."""
    if candidate_data.job_post_id:
        job = await _get_owned_job(db, candidate_data.job_post_id, user)
        if job is None:
            raise HTTPException(status_code=404, detail="Job post not found")
        if job.status in (JobPostStatus.CLOSED.value, JobPostStatus.ARCHIVED.value):
            raise HTTPException(status_code=409, detail="This job is closed. Reopen it to invite people.")
    db_candidate = Candidate(
        name=candidate_data.name,
        email=candidate_data.email,
        role=candidate_data.role,
        job_post_id=candidate_data.job_post_id,
        resume_url=candidate_data.resume_url or "",
        status=CandidateStatus.INVITED.value,
    )
    db.add(db_candidate)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=409, detail=f"{candidate_data.email} is already invited to this job."
        ) from exc
    await db.refresh(db_candidate)

    return Candidate(
        id=db_candidate.id,
        name=db_candidate.name,
        email=db_candidate.email,
        role=db_candidate.role,
        resume_url=db_candidate.resume_url,
        created_at=db_candidate.created_at,
        status=db_candidate.status,
        job_post_id=db_candidate.job_post_id,
        interview_link=db_candidate.interview_link,
        interview_link_expires_at=db_candidate.interview_link_expires_at,
    )


async def update_candidate_status(
    db: AsyncSession, candidate_id: str, status: str, *, user
) -> Candidate | None:
    """Update candidate status (None if missing or not owned by the user)."""
    allowed = {member.value for member in CandidateStatus}
    if status not in allowed:
        raise HTTPException(
            status_code=422,
            detail="Invalid status. Allowed: " + ", ".join(sorted(allowed)),
        )
    candidate = await _get_owned_candidate(db, candidate_id, user)
    if not candidate:
        return None

    candidate.status = status
    await db.commit()
    await db.refresh(candidate)

    return Candidate(
        id=candidate.id,
        name=candidate.name,
        email=candidate.email,
        role=candidate.role,
        resume_url=candidate.resume_url,
        created_at=candidate.created_at,
        status=candidate.status,
        job_post_id=candidate.job_post_id,
        interview_link=candidate.interview_link,
        interview_link_expires_at=candidate.interview_link_expires_at,
    )
