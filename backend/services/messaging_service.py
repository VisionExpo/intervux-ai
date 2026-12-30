"""Messages between a recruiter and a candidate they interviewed.

The recruiter writes first, and may do so once the candidate has finished an interview
for one of their jobs. After that either side can write.
"""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.security.jwt_service import Role, TokenData
from backend.models.candidate_portal import CandidateProfile, Notification
from backend.models.messaging import Conversation, Message
from backend.services.talent_service import has_interviewed

# The newest messages a conversation shows.
SHOWN_MESSAGES = 200


def _mine(user: TokenData):
    """Limits a query on conversations joined with profiles to the user's own."""
    if user.role == Role.CANDIDATE:
        return CandidateProfile.user_id == user.user_id
    return Conversation.recruiter_id == user.user_id


def _unread(user: TokenData):
    return Message.read_at.is_(None) & (
        Message.from_recruiter.is_(user.role == Role.CANDIDATE)
    )


async def _get_mine(
    db: AsyncSession, conversation_id: int, user: TokenData
) -> tuple[Conversation, CandidateProfile]:
    row = (
        await db.execute(
            select(Conversation, CandidateProfile)
            .join(CandidateProfile, CandidateProfile.id == Conversation.candidate_profile_id)
            .where(Conversation.id == conversation_id, _mine(user))
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return row[0], row[1]


async def list_conversations(db: AsyncSession, user: TokenData, page: int, limit: int) -> list[dict]:
    """The user's conversations, latest message first."""
    limit = max(1, min(limit, 100))
    totals = (
        select(
            Message.conversation_id,
            func.max(Message.id).label("last_id"),
            func.sum(case((_unread(user), 1), else_=0)).label("unread"),
        )
        .group_by(Message.conversation_id)
        .subquery()
    )
    rows = await db.execute(
        select(Conversation, CandidateProfile.name, Message, totals.c.unread)
        .join(CandidateProfile, CandidateProfile.id == Conversation.candidate_profile_id)
        .join(totals, totals.c.conversation_id == Conversation.id)
        .join(Message, Message.id == totals.c.last_id)
        .where(_mine(user))
        .order_by(Message.id.desc())
        .offset((max(page, 1) - 1) * limit)
        .limit(limit)
    )
    is_candidate = user.role == Role.CANDIDATE
    return [
        {
            "id": conversation.id,
            "with_name": conversation.recruiter_name if is_candidate else candidate_name,
            "last_message": last.body,
            "last_message_at": last.created_at,
            "unread": unread,
        }
        for conversation, candidate_name, last, unread in rows.all()
    ]


async def count_unread(db: AsyncSession, user: TokenData) -> int:
    return await db.scalar(
        select(func.count(Message.id))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(CandidateProfile, CandidateProfile.id == Conversation.candidate_profile_id)
        .where(_mine(user), _unread(user))
    )


async def open_conversation(db: AsyncSession, conversation_id: int, user: TokenData) -> dict:
    """The newest messages, oldest first. Those from the other side become read."""
    conversation, profile = await _get_mine(db, conversation_id, user)
    newest = (
        (
            await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.id.desc())
                .limit(SHOWN_MESSAGES)
            )
        )
        .scalars()
        .all()
    )
    is_candidate = user.role == Role.CANDIDATE
    result = {
        "id": conversation.id,
        "with_name": conversation.recruiter_name if is_candidate else profile.name,
        "profile_id": None if is_candidate else profile.id,
        "messages": [
            {
                "id": message.id,
                "mine": message.from_recruiter != is_candidate,
                "body": message.body,
                "created_at": message.created_at,
            }
            for message in reversed(newest)
        ],
    }
    if newest:
        # Only up to the newest one returned, so a message arriving meanwhile stays unread.
        await db.execute(
            update(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.id <= newest[0].id,
                _unread(user),
            )
            .values(read_at=datetime.now(timezone.utc).replace(tzinfo=None))
        )
        await db.commit()
    return result


async def _add_message(
    db: AsyncSession, conversation: Conversation, profile: CandidateProfile, user: TokenData, body: str
) -> None:
    from_recruiter = user.role != Role.CANDIDATE
    if from_recruiter:
        # One notification until the candidate has read what is waiting, not one per message.
        waiting = await db.execute(
            select(Message.id)
            .where(
                Message.conversation_id == conversation.id,
                Message.from_recruiter.is_(True),
                Message.read_at.is_(None),
            )
            .limit(1)
        )
        if waiting.first() is None:
            db.add(
                Notification(
                    user_id=profile.user_id,
                    type="message",
                    message=f"{conversation.recruiter_name} sent you a message.",
                )
            )
    db.add(Message(conversation_id=conversation.id, from_recruiter=from_recruiter, body=body))
    await db.commit()


async def reply(db: AsyncSession, conversation_id: int, user: TokenData, body: str) -> None:
    conversation, profile = await _get_mine(db, conversation_id, user)
    await _add_message(db, conversation, profile, user, body)


async def message_candidate(db: AsyncSession, profile_id: int, user: TokenData, body: str) -> int:
    """Write to an interviewed candidate, in the existing conversation if there is one."""
    if not await has_interviewed(db, profile_id, user):
        raise HTTPException(
            status_code=404, detail="You can message a candidate after they finish your interview."
        )
    existing = select(Conversation).where(
        Conversation.recruiter_id == user.user_id, Conversation.candidate_profile_id == profile_id
    )
    conversation = await db.scalar(existing)
    if conversation is None:
        conversation = Conversation(
            recruiter_id=user.user_id,
            recruiter_name=user.name or "Recruiter",
            candidate_profile_id=profile_id,
        )
        db.add(conversation)
        try:
            await db.flush()
        except IntegrityError:  # a second click created it first
            await db.rollback()
            conversation = await db.scalar(existing)
    conversation_id = conversation.id
    profile = await db.get(CandidateProfile, profile_id)
    await _add_message(db, conversation, profile, user, body)
    return conversation_id
