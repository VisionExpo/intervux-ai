from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, JSON, UniqueConstraint

from backend.infrastructure.database.database import Base
from backend.models import candidate_portal  # noqa: F401  (registers candidate_profiles for the foreign key)


class ExperienceLevel(str, Enum):
    ENTRY = "entry"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    EXECUTIVE = "executive"


class JobPostStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"
    ARCHIVED = "archived"


class CandidateStatus(str, Enum):
    INVITED = "invited"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class JobPost(Base):
    __tablename__ = "job_posts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = Column(String, nullable=True)

    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    required_skills = Column(JSON, default=list)
    experience_level = Column(String, nullable=False, default=ExperienceLevel.MID.value)
    salary_range_min = Column(Integer, nullable=True)
    salary_range_max = Column(Integer, nullable=True)
    employment_type = Column(String, nullable=True, default="full-time")
    location = Column(String, nullable=True)

    interview_focus_areas = Column(JSON, default=list)
    evaluation_weights = Column(JSON, default=dict)

    # Match score (0-100) at which an applicant is invited to interview.
    # NULL: people join by invitation only, and candidates do not see the job.
    pass_mark = Column(Integer, nullable=True)

    status = Column(String, nullable=False, default=JobPostStatus.DRAFT.value)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
    
    # Legacy fields
    ai_interview_enabled = Column(String, nullable=False, default="false")
    interview_limit = Column(Integer, nullable=True)



class Candidate(Base):
    """One person's invitation to interview for one job post."""

    __tablename__ = "candidates"
    __table_args__ = (
        UniqueConstraint("job_post_id", "email", name="uq_candidates_job_post_id_email"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    role = Column(String, nullable=False)
    resume_url = Column(String, nullable=True)
    status = Column(String, nullable=False, default=CandidateStatus.INVITED.value)
    job_post_id = Column(String, ForeignKey("job_posts.id"), nullable=True)
    # The account that accepted this invitation, and so may take its interview.
    candidate_profile_id = Column(
        Integer, ForeignKey("candidate_profiles.id"), nullable=True, index=True
    )
    interview_link = Column(String, nullable=True)
    interview_link_expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)


class JobApplication(Base):
    """A candidate's application to a job, scored once when it is sent."""

    __tablename__ = "job_applications"
    __table_args__ = (
        UniqueConstraint(
            "job_post_id", "candidate_profile_id", name="uq_job_applications_job_profile"
        ),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    job_post_id = Column(String, ForeignKey("job_posts.id", ondelete="CASCADE"), nullable=False)
    candidate_profile_id = Column(
        Integer, ForeignKey("candidate_profiles.id"), nullable=False, index=True
    )
    email = Column(String, nullable=False)
    score = Column(Integer, nullable=False)
    pass_mark = Column(Integer, nullable=False)  # the job's pass mark at that moment
    matched_skills = Column(JSON, nullable=False, default=list)
    missing_skills = Column(JSON, nullable=False, default=list)
    # The interview invitation it earned; NULL when the score was below the pass mark.
    invitation_id = Column(String, ForeignKey("candidates.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)


class JobInvite(Base):
    """A recruiter asking someone to apply to a job.

    It is not an interview invitation (that is `Candidate`): the person still applies and
    is scored like everyone else.
    """

    __tablename__ = "job_invites"
    __table_args__ = (
        UniqueConstraint("job_post_id", "candidate_profile_id", name="uq_job_invites_job_profile"),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    job_post_id = Column(String, ForeignKey("job_posts.id", ondelete="CASCADE"), nullable=False)
    candidate_profile_id = Column(
        Integer, ForeignKey("candidate_profiles.id"), nullable=False, index=True
    )
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    candidate_id = Column(String, ForeignKey("candidates.id"), nullable=False)
    role = Column(String, nullable=False)
    overall_score = Column(Float, nullable=True)
    technical_score = Column(Float, nullable=True)
    communication_score = Column(Float, nullable=True)
    problem_solving_score = Column(Float, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    interview_id = Column(String, ForeignKey("interviews.id"), nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=True)
    score = Column(Float, nullable=True)
    feedback = Column(Text, nullable=True)


class InterviewReplaySegment(Base):
    __tablename__ = "interview_replay_segments"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    interview_id = Column(String, ForeignKey("interviews.id"), nullable=False)
    question = Column(Text, nullable=False)
    transcript = Column(Text, nullable=True)
    audio_url = Column(String, nullable=True)
    score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
