"""Messages inside the app. Recruiters and candidates use the same addresses."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.security.jwt_service import Role, TokenData
from backend.core.security.rbac import require_any_role, require_recruiter
from backend.infrastructure.database.database import get_db
from backend.services.messaging_service import (
    count_unread,
    list_conversations,
    message_candidate,
    open_conversation,
    reply,
)

router = APIRouter()
require_participant = require_any_role([Role.CANDIDATE, Role.RECRUITER, Role.ADMIN])


class ConversationSummary(BaseModel):
    id: int
    with_name: str
    last_message: str
    last_message_at: datetime
    unread: int


class MessageItem(BaseModel):
    id: int
    mine: bool
    body: str
    created_at: datetime


class ConversationDetail(BaseModel):
    id: int
    with_name: str
    profile_id: int | None  # for the recruiter's link to the candidate
    messages: list[MessageItem]


class MessageBody(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


@router.get("", response_model=list[ConversationSummary])
async def get_conversations(
    page: int = 1,
    limit: int = 20,
    user: TokenData = Depends(require_participant),
    db: AsyncSession = Depends(get_db),
):
    return await list_conversations(db, user, page, limit)


@router.get("/unread")
async def get_unread(
    user: TokenData = Depends(require_participant), db: AsyncSession = Depends(get_db)
):
    return {"count": await count_unread(db, user)}


@router.post("/to-candidate/{profile_id}")
async def send_to_candidate(
    profile_id: int,
    message: MessageBody,
    user: TokenData = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db),
):
    """Write to a candidate the recruiter has interviewed."""
    return {"conversation_id": await message_candidate(db, profile_id, user, message.body)}


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: int,
    user: TokenData = Depends(require_participant),
    db: AsyncSession = Depends(get_db),
):
    """Open a conversation, which marks what the other side wrote as read."""
    return await open_conversation(db, conversation_id, user)


@router.post("/{conversation_id}")
async def send_reply(
    conversation_id: int,
    message: MessageBody,
    user: TokenData = Depends(require_participant),
    db: AsyncSession = Depends(get_db),
):
    await reply(db, conversation_id, user, message.body)
    return {"message": "Sent"}
