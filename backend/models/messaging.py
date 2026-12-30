"""Messages between a recruiter and a candidate they interviewed."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from backend.infrastructure.database.database import Base
from backend.models import candidate_portal  # noqa: F401  (registers candidate_profiles for the foreign key)


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Conversation(Base):
    """One per recruiter and candidate, whatever the number of jobs between them."""

    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint(
            "recruiter_id", "candidate_profile_id", name="uq_conversations_recruiter_profile"
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    recruiter_id = Column(String, nullable=False)
    # Kept here because recruiter accounts can live outside the users table (demo accounts).
    recruiter_name = Column(String, nullable=False)
    candidate_profile_id = Column(
        Integer, ForeignKey("candidate_profiles.id"), nullable=False, index=True
    )
    created_at = Column(DateTime, default=_now, nullable=False)


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(
        Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_recruiter = Column(Boolean, nullable=False)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_now, nullable=False)
    read_at = Column(DateTime, nullable=True)  # when the other side opened it
