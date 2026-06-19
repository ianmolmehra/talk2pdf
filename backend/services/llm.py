"""LLM inference — RAG-based Q&A over retrieved PDF chunks."""
from __future__ import annotations

import logging

from openai import OpenAI

from ..core.config import get_settings
from .vector_store import retrieve

logger = logging.getLogger(__name__)
settings = get_settings()

SYSTEM_PROMPT = """\
You are Talk2PDF, an expert AI assistant that answers questions strictly \
based on the provided PDF content.

Rules:
- Answer ONLY from the <context> blocks below. Do not use prior knowledge.
- If the answer is not in the context, say: "I couldn't find that in the document."
- Cite pages in your answer using notation like (p. 3) or (pp. 3–4).
- Be concise yet thorough. Use markdown for structure when helpful.
- Never fabricate citations or invent content.
"""


def _format_context(chunks: list[dict]) -> str:
    parts = []
    for c in chunks:
        parts.append(
            f"<context page={c['page']} score={c['score']:.3f}>\n{c['text']}\n</context>"
        )
    return "\n\n".join(parts)


def answer(
    pdf_id: int,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> dict:
    """
    Run RAG pipeline:
      1. Retrieve top-k chunks from ChromaDB
      2. Build prompt with context
      3. Call OpenAI chat completion
      4. Return answer + sources
    """
    history = history or []
    client = OpenAI(api_key=settings.openai_api_key)

    # ── Retrieval ──────────────────────────────────────────────────────────────
    chunks = retrieve(pdf_id, question)
    if not chunks:
        return {
            "answer": "I couldn't find relevant content in this document. "
                      "Please make sure the PDF has been fully processed.",
            "sources": [],
            "model": settings.openai_model,
            "pdf_id": pdf_id,
        }

    context_block = _format_context(chunks)

    # ── Messages ───────────────────────────────────────────────────────────────
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Inject last N turns from history for multi-turn awareness
    for turn in history[-6:]:
        if turn.get("role") in ("user", "assistant") and turn.get("content"):
            messages.append({"role": turn["role"], "content": turn["content"]})

    # Final user turn with context injected
    messages.append({
        "role": "user",
        "content": f"{context_block}\n\nQuestion: {question}",
    })

    # ── Completion ─────────────────────────────────────────────────────────────
    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=messages,
        max_tokens=settings.max_tokens,
        temperature=settings.temperature,
    )

    answer_text = response.choices[0].message.content.strip()

    sources = [
        {"page": c["page"], "text": c["text"][:300], "score": c["score"]}
        for c in chunks
    ]

    logger.info(
        "RAG answer — pdf_id=%d, chunks=%d, tokens_used=%d",
        pdf_id,
        len(chunks),
        response.usage.total_tokens,
    )

    return {
        "answer": answer_text,
        "sources": sources,
        "model": settings.openai_model,
        "pdf_id": pdf_id,
    }
