"""
Legacy Resume Upload Route

This route previously called the text parser directly.
It now goes through the unified ResumeParserService so it benefits
from the same Gemini primary + text fallback chain as the rest of the platform.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.core.logging.logger import get_logger
from backend.core.security.jwt_service import Role, TokenData, get_current_user
from backend.core.security.upload_validation import (
    RESUME_ROOT,
    read_validated_upload,
    reject_oversized_request,
    safe_stored_filename,
    stored_resume_path,
)
from backend.services.resume_parser_service import parse_resume_from_bytes
import asyncio

logger = get_logger(__name__)

router = APIRouter()


class ResumeProfile(BaseModel):
    """Response schema for the legacy upload endpoint."""

    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: List[str] = []
    companies: List[str] = []
    education: List[str] = []
    parser_used: str = "unknown"


@router.post("/upload", response_model=ResumeProfile)
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    current_user: TokenData = Depends(get_current_user),
):
    """
    Upload a resume file and return extracted entities.

    Supports PDF, DOCX, and TXT. Uses the unified ResumeParserService
    (Gemini vision primary, pdfplumber+spaCy fallback).
    """
    if current_user.role != Role.CANDIDATE:
        raise HTTPException(status_code=403, detail="Only candidates can upload resumes")

    reject_oversized_request(request)
    upload = await read_validated_upload(file, {".pdf", ".docx", ".txt"})

    try:
        parsed = await asyncio.to_thread(
            parse_resume_from_bytes, safe_stored_filename(upload.extension), upload.content
        )
    except Exception as exc:
        logger.exception("Legacy resume parsing failed")
        raise HTTPException(status_code=500, detail="Resume parsing failed.") from exc

    return ResumeProfile(
        name=parsed.name,
        email=parsed.email,
        phone=parsed.phone,
        skills=parsed.skills,
        companies=parsed.companies,
        education=parsed.education,
        parser_used=parsed.parser_used,
    )


@router.get("/files/{user_id}/{filename}")
async def get_resume_file(
    user_id: str,
    filename: str,
    current_user: TokenData = Depends(get_current_user),
):
    """Return a resume only to its owner or an administrator."""
    if current_user.role != Role.ADMIN and (
        current_user.role != Role.CANDIDATE or current_user.user_id != user_id
    ):
        raise HTTPException(status_code=404, detail="Resume not found")

    resume_path = stored_resume_path(RESUME_ROOT, user_id, filename)
    if resume_path is None:
        raise HTTPException(status_code=404, detail="Resume not found")

    return FileResponse(resume_path, filename=filename)
