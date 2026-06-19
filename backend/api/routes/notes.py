"""Notes CRUD — attach annotations to any page in a PDF."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...core.database import Note, PDFDocument, get_db
from ...models.schemas import NoteCreate, NoteOut, NoteUpdate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/notes", tags=["Notes"])


def _assert_pdf_exists(pdf_id: int, db: Session) -> None:
    if not db.query(PDFDocument).filter(PDFDocument.id == pdf_id).first():
        raise HTTPException(status_code=404, detail="PDF not found.")


@router.post("/", response_model=NoteOut, status_code=201)
def create_note(body: NoteCreate, db: Session = Depends(get_db)):
    _assert_pdf_exists(body.pdf_id, db)
    note = Note(**body.model_dump())
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("/pdf/{pdf_id}", response_model=list[NoteOut])
def list_notes(
    pdf_id: int,
    page: int | None = None,
    db: Session = Depends(get_db),
):
    _assert_pdf_exists(pdf_id, db)
    q = db.query(Note).filter(Note.pdf_id == pdf_id)
    if page is not None:
        q = q.filter(Note.page_number == page)
    return q.order_by(Note.created_at.asc()).all()


@router.get("/{note_id}", response_model=NoteOut)
def get_note(note_id: int, db: Session = Depends(get_db)):
    note = db.query(Note).filter(Note.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    return note


@router.patch("/{note_id}", response_model=NoteOut)
def update_note(note_id: int, body: NoteUpdate, db: Session = Depends(get_db)):
    note = db.query(Note).filter(Note.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(note, field, value)

    db.commit()
    db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=204)
def delete_note(note_id: int, db: Session = Depends(get_db)):
    note = db.query(Note).filter(Note.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    db.delete(note)
    db.commit()
