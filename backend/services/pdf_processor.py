"""PDF ingestion: extract text per page, chunk, return structured data."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF

from ..core.config import get_settings

settings = get_settings()


@dataclass
class TextChunk:
    text: str
    page: int
    chunk_index: int
    char_start: int
    char_end: int


@dataclass
class PageContent:
    page_number: int          # 1-based
    text: str
    char_count: int


def extract_pages(pdf_path: str | Path) -> list[PageContent]:
    """Extract text from every page of a PDF."""
    path = Path(pdf_path)
    pages: list[PageContent] = []

    with fitz.open(str(path)) as doc:
        for i, page in enumerate(doc):
            raw = page.get_text("text")
            # Normalize whitespace while preserving paragraph breaks
            cleaned = re.sub(r"\n{3,}", "\n\n", raw).strip()
            pages.append(PageContent(
                page_number=i + 1,
                text=cleaned,
                char_count=len(cleaned),
            ))

    return pages


def chunk_pages(
    pages: list[PageContent],
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[TextChunk]:
    """
    Slide a fixed-size window over each page's text.
    Chunks never cross page boundaries so source attribution is exact.
    """
    size = chunk_size or settings.chunk_size
    ov = overlap or settings.chunk_overlap
    chunks: list[TextChunk] = []
    global_idx = 0

    for page in pages:
        text = page.text
        if not text.strip():
            continue

        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            snippet = text[start:end].strip()
            if snippet:
                chunks.append(TextChunk(
                    text=snippet,
                    page=page.page_number,
                    chunk_index=global_idx,
                    char_start=start,
                    char_end=end,
                ))
                global_idx += 1
            if end == len(text):
                break
            start += size - ov

    return chunks


def get_page_count(pdf_path: str | Path) -> int:
    with fitz.open(str(pdf_path)) as doc:
        return doc.page_count
