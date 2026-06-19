"""PDF upload, list, and delete endpoints."""
from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.database import PDFDocument, get_db
from ...models.schemas import PDFDocumentOut
from ...services.pdf_processor import chunk_pages, extract_pages, get_page_count
from ...services.vector_store import delete_collection, embed_and_store

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/pdfs", tags=["PDFs"])

ALLOWED_CONTENT_TYPES = {"application/pdf"}
MAX_FILE_SIZE_MB = 50


def _ingest(pdf_id: int, pdf_path: Path, db: Session) -> None:
    """Background task: extract → chunk → embed → update DB status."""
    try:
        pages = extract_pages(pdf_path)
        chunks = chunk_pages(pages)
        count = embed_and_store(pdf_id, chunks)

        doc = db.query(PDFDocument).filter(PDFDocument.id == pdf_id).first()
        if doc:
            doc.chunk_count = count
            doc.status = "ready"
            db.commit()
        logger.info("Ingested pdf_id=%d → %d chunks", pdf_id, count)

    except Exception as exc:
        logger.exception("Ingestion failed for pdf_id=%d: %s", pdf_id, exc)
        doc = db.query(PDFDocument).filter(PDFDocument.id == pdf_id).first()
        if doc:
            doc.status = "error"
            db.commit()


@router.post("/upload", response_model=PDFDocumentOut, status_code=201)
async def upload_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload a PDF and trigger background ingestion."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")

    # Read into memory to check size
    data = await file.read()
    size_mb = len(data) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {MAX_FILE_SIZE_MB} MB limit.",
        )

    # Persist to disk
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}.pdf"
    pdf_path = settings.upload_dir / safe_name
    pdf_path.write_bytes(data)

    page_count = get_page_count(pdf_path)

    # Save metadata
    doc = PDFDocument(
        filename=safe_name,
        original_name=file.filename or "upload.pdf",
        file_path=str(pdf_path),
        file_size=len(data),
        page_count=page_count,
        status="processing",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    background_tasks.add_task(_ingest, doc.id, pdf_path, db)

    logger.info("Uploaded %s → pdf_id=%d", file.filename, doc.id)
    return doc


@router.get("/", response_model=list[PDFDocumentOut])
def list_pdfs(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    return db.query(PDFDocument).order_by(PDFDocument.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/{pdf_id}", response_model=PDFDocumentOut)
def get_pdf(pdf_id: int, db: Session = Depends(get_db)):
    doc = db.query(PDFDocument).filter(PDFDocument.id == pdf_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="PDF not found.")
    return doc


@router.delete("/{pdf_id}", status_code=204)
def delete_pdf(pdf_id: int, db: Session = Depends(get_db)):
    doc = db.query(PDFDocument).filter(PDFDocument.id == pdf_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="PDF not found.")

    # Remove file
    path = Path(doc.file_path)
    if path.exists():
        path.unlink()

    # Remove vector store
    delete_collection(pdf_id)

    db.delete(doc)
    db.commit()
