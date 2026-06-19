"""ChromaDB vector store — per-PDF collections with OpenAI embeddings."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings
from openai import OpenAI

from ..core.config import get_settings
from .pdf_processor import TextChunk

logger = logging.getLogger(__name__)
settings = get_settings()


def _chroma_client() -> chromadb.Client:
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(settings.chroma_dir),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _openai_client() -> OpenAI:
    return OpenAI(api_key=settings.openai_api_key)


def _collection_name(pdf_id: int) -> str:
    return f"pdf_{pdf_id}"


# ── Ingestion ─────────────────────────────────────────────────────────────────

def embed_and_store(pdf_id: int, chunks: list[TextChunk]) -> int:
    """Embed chunks with OpenAI and upsert into ChromaDB. Returns chunk count."""
    if not chunks:
        return 0

    client = _openai_client()
    chroma = _chroma_client()
    collection = chroma.get_or_create_collection(
        name=_collection_name(pdf_id),
        metadata={"hnsw:space": "cosine"},
    )

    # Batch embed (max 2048 texts per call)
    texts = [c.text for c in chunks]
    batch_size = 512
    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        response = client.embeddings.create(
            model=settings.openai_embedding_model,
            input=batch,
        )
        all_embeddings.extend([r.embedding for r in response.data])
        logger.info("Embedded batch %d/%d", i + batch_size, len(texts))

    ids = [f"{pdf_id}_{c.chunk_index}" for c in chunks]
    metadatas = [
        {
            "pdf_id": pdf_id,
            "page": c.page,
            "chunk_index": c.chunk_index,
            "char_start": c.char_start,
            "char_end": c.char_end,
        }
        for c in chunks
    ]

    collection.upsert(
        ids=ids,
        embeddings=all_embeddings,
        documents=texts,
        metadatas=metadatas,
    )

    return len(chunks)


# ── Retrieval ─────────────────────────────────────────────────────────────────

def retrieve(
    pdf_id: int,
    query: str,
    top_k: int | None = None,
) -> list[dict]:
    """Return top-k most relevant chunks for a query."""
    k = top_k or settings.top_k_chunks

    client = _openai_client()
    chroma = _chroma_client()

    try:
        collection = chroma.get_collection(_collection_name(pdf_id))
    except Exception:
        logger.warning("Collection for pdf_id=%d not found", pdf_id)
        return []

    # Embed the query
    q_embed = client.embeddings.create(
        model=settings.openai_embedding_model,
        input=[query],
    ).data[0].embedding

    results = collection.query(
        query_embeddings=[q_embed],
        n_results=min(k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        chunks.append({
            "text": doc,
            "page": meta["page"],
            "chunk_index": meta["chunk_index"],
            "score": round(1 - dist, 4),  # cosine similarity
        })

    return sorted(chunks, key=lambda x: x["score"], reverse=True)


# ── Housekeeping ──────────────────────────────────────────────────────────────

def delete_collection(pdf_id: int) -> None:
    chroma = _chroma_client()
    try:
        chroma.delete_collection(_collection_name(pdf_id))
    except Exception:
        pass
