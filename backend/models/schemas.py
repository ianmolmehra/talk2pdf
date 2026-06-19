"""Pydantic schemas for request/response validation."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── PDF ───────────────────────────────────────────────────────────────────────

class PDFDocumentOut(BaseModel):
    id: int
    filename: str
    original_name: str
    file_size: int
    page_count: int
    chunk_count: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Chat ──────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    history: list[dict[str, str]] = Field(default_factory=list)


class SourceChunk(BaseModel):
    page: int
    text: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    model: str
    pdf_id: int


class ChatMessageOut(BaseModel):
    id: int
    pdf_id: int
    role: str
    content: str
    sources: str | None
    confidence: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Notes ─────────────────────────────────────────────────────────────────────

class NoteCreate(BaseModel):
    pdf_id: int
    page_number: int | None = None
    content: str = Field(..., min_length=1, max_length=10_000)
    highlight_text: str | None = None
    color: str = "#FBBF24"


class NoteUpdate(BaseModel):
    content: str | None = Field(None, min_length=1, max_length=10_000)
    page_number: int | None = None
    highlight_text: str | None = None
    color: str | None = None


class NoteOut(BaseModel):
    id: int
    pdf_id: int
    page_number: int | None
    content: str
    highlight_text: str | None
    color: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Health ────────────────────────────────────────────────────────────────────

class HealthOut(BaseModel):
    status: str
    version: str
    llm_model: str
    embedding_model: str
