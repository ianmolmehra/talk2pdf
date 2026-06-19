"""Talk2PDF — FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes import chat, notes, pdf
from .core.config import get_settings
from .core.database import create_tables
from .models.schemas import HealthOut

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Talk2PDF …")
    create_tables()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    logger.info("DB tables ensured. Upload dir: %s", settings.upload_dir)
    yield
    logger.info("Shutting down Talk2PDF.")


app = FastAPI(
    title="Talk2PDF",
    description=(
        "Upload any PDF and have a conversation with it. "
        "Powered by OpenAI embeddings + GPT-4o RAG pipeline."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(pdf.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(notes.router, prefix="/api/v1")


@app.get("/health", response_model=HealthOut, tags=["System"])
def health():
    return HealthOut(
        status="ok",
        version="1.0.0",
        llm_model=settings.openai_model,
        embedding_model=settings.openai_embedding_model,
    )


# ── Serve frontend ────────────────────────────────────────────────────────────
try:
    app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
except RuntimeError:
    logger.warning("No frontend/ directory found — skipping static mount.")
