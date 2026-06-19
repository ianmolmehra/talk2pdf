"""Chat endpoints — ask questions about a PDF using RAG."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...core.database import ChatMessage, PDFDocument, get_db
from ...models.schemas import ChatMessageOut, ChatRequest, ChatResponse, SourceChunk
from ...services.llm import answer

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pdfs/{pdf_id}/chat", tags=["Chat"])


def _get_ready_pdf(pdf_id: int, db: Session) -> PDFDocument:
    doc = db.query(PDFDocument).filter(PDFDocument.id == pdf_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="PDF not found.")
    if doc.status != "ready":
        raise HTTPException(
            status_code=409,
            detail=f"PDF is still being processed (status: {doc.status}). "
                   "Please retry in a moment.",
        )
    return doc


@router.post("/", response_model=ChatResponse)
def ask(
    pdf_id: int,
    req: ChatRequest,
    db: Session = Depends(get_db),
):
    """Ask a question about the PDF. Returns answer + cited source chunks."""
    _get_ready_pdf(pdf_id, db)

    result = answer(pdf_id=pdf_id, question=req.question, history=req.history)

    # Persist conversation
    user_msg = ChatMessage(
        pdf_id=pdf_id,
        role="user",
        content=req.question,
    )
    db.add(user_msg)

    assistant_msg = ChatMessage(
        pdf_id=pdf_id,
        role="assistant",
        content=result["answer"],
        sources=json.dumps(result["sources"]),
        confidence=result["sources"][0]["score"] if result["sources"] else None,
    )
    db.add(assistant_msg)
    db.commit()

    sources = [SourceChunk(**s) for s in result["sources"]]
    return ChatResponse(
        answer=result["answer"],
        sources=sources,
        model=result["model"],
        pdf_id=pdf_id,
    )


@router.get("/history", response_model=list[ChatMessageOut])
def get_history(
    pdf_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """Retrieve conversation history for a PDF."""
    _get_ready_pdf(pdf_id, db)
    return (
        db.query(ChatMessage)
        .filter(ChatMessage.pdf_id == pdf_id)
        .order_by(ChatMessage.created_at.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.delete("/history", status_code=204)
def clear_history(pdf_id: int, db: Session = Depends(get_db)):
    """Clear all chat history for a PDF."""
    _get_ready_pdf(pdf_id, db)
    db.query(ChatMessage).filter(ChatMessage.pdf_id == pdf_id).delete()
    db.commit()
