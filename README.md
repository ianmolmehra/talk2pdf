# Talk2PDF 📄💬

> Upload any PDF. Ask questions in natural language. Get cited answers — powered by OpenAI GPT-4o and a RAG pipeline backed by ChromaDB.

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-412991?logo=openai&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector--store-FF6F00)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Features

- **Upload & ingest** — drag-and-drop any PDF (up to 50 MB); text is extracted page-by-page with PyMuPDF
- **RAG Q&A** — questions are answered using only the document's content, with exact page citations (e.g. *p. 3*)
- **Multi-turn chat** — conversation history is preserved so you can ask follow-up questions naturally
- **Annotated notes** — attach colour-coded notes to specific pages; jump straight to any page from a note
- **Chat history** — all conversations are persisted in SQLite and reloaded when you return
- **Clean UI** — dark-mode interface with PDF viewer, chat panel, and notes panel side by side
- **REST API** — fully documented at `/docs` (Swagger) and `/redoc`
- **Docker** — single `docker compose up` gets you running

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        Browser (SPA)                         │
│  ┌─────────────┐  ┌──────────────────┐  ┌────────────────┐  │
│  │  PDF Viewer │  │  Chat Interface  │  │  Notes Panel   │  │
│  └──────┬──────┘  └────────┬─────────┘  └───────┬────────┘  │
└─────────┼──────────────────┼────────────────────┼───────────┘
          │                  │    REST / JSON      │
          ▼                  ▼                     ▼
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                           │
│                                                             │
│  POST /api/v1/pdfs/upload    ──►  Background Ingestion      │
│  GET  /api/v1/pdfs/          ──►  List PDFs                 │
│  POST /api/v1/pdfs/{id}/chat ──►  RAG Q&A                   │
│  CRUD /api/v1/notes/         ──►  Notes                     │
└────────┬──────────────────────────────┬────────────────────-┘
         │ PyMuPDF                       │ OpenAI API
         ▼                               ▼
┌─────────────────┐          ┌─────────────────────────────┐
│  PDF Processor  │          │        RAG Pipeline          │
│  • Text extract │          │                             │
│  • Page chunk   │─embed──► │  text-embedding-3-small     │
│  • 800-char     │          │          ▼                  │
│    sliding win  │          │      ChromaDB               │
└─────────────────┘          │   (cosine similarity)       │
                             │          ▼                  │
                             │    Top-K chunks             │
                             │          ▼                  │
                             │     GPT-4o prompt           │
                             │   (context + history)       │
                             │          ▼                  │
                             │    Answer + citations       │
                             └─────────────────────────────┘
         │
         ▼
┌─────────────────┐
│   SQLite DB     │
│  • PDFDocument  │
│  • ChatMessage  │
│  • Note         │
└─────────────────┘
```

### RAG Pipeline Detail

| Step | What happens |
|------|-------------|
| **Extract** | PyMuPDF reads each page, removes boilerplate whitespace |
| **Chunk** | Sliding window (800 chars, 150 overlap) — never crossing page boundaries |
| **Embed** | OpenAI `text-embedding-3-small` in batches of 512 |
| **Store** | ChromaDB persistent collection per PDF (cosine space) |
| **Retrieve** | Query embedded → top-6 nearest chunks returned with similarity score |
| **Generate** | GPT-4o receives system prompt + context blocks + conversation history → cites pages |

---

## Quickstart

### Option A — Local (recommended for dev)

```bash
# 1. Clone
git clone https://github.com/yourname/talk2pdf.git
cd talk2pdf

# 2. Create virtualenv
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure
cp .env.example .env
# → open .env and set OPENAI_API_KEY=sk-...

# 5. Run
uvicorn backend.main:app --reload --port 8000
```

Open **http://localhost:8000** — the frontend is served automatically.

### Option B — Docker

```bash
cp .env.example .env
# → set OPENAI_API_KEY in .env

docker compose up --build
```

Open **http://localhost:8000**.

---

## API Reference

Interactive docs at **http://localhost:8000/docs**

### PDFs

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/pdfs/upload` | Upload a PDF (multipart/form-data) |
| `GET` | `/api/v1/pdfs/` | List all PDFs |
| `GET` | `/api/v1/pdfs/{id}` | Get PDF metadata |
| `DELETE` | `/api/v1/pdfs/{id}` | Delete PDF + vectors + history |

### Chat

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/pdfs/{id}/chat/` | Ask a question; returns answer + sources |
| `GET` | `/api/v1/pdfs/{id}/chat/history` | Retrieve conversation history |
| `DELETE` | `/api/v1/pdfs/{id}/chat/history` | Clear conversation |

**Chat request body:**
```json
{
  "question": "What are the main conclusions?",
  "history": [
    { "role": "user",      "content": "..." },
    { "role": "assistant", "content": "..." }
  ]
}
```

**Chat response:**
```json
{
  "answer": "The main conclusions are… (p. 4)",
  "sources": [
    { "page": 4, "text": "…excerpt…", "score": 0.921 }
  ],
  "model": "gpt-4o",
  "pdf_id": 1
}
```

### Notes

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/notes/` | Create note |
| `GET` | `/api/v1/notes/pdf/{pdf_id}` | List notes (optional `?page=N`) |
| `PATCH` | `/api/v1/notes/{id}` | Update note |
| `DELETE` | `/api/v1/notes/{id}` | Delete note |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | **Required.** Your OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o` | Chat completion model |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `CHUNK_SIZE` | `800` | Characters per chunk |
| `CHUNK_OVERLAP` | `150` | Overlap between adjacent chunks |
| `TOP_K_CHUNKS` | `6` | Chunks retrieved per query |
| `MAX_TOKENS` | `2048` | Max LLM output tokens |
| `TEMPERATURE` | `0.2` | LLM temperature (lower = more factual) |
| `UPLOAD_DIR` | `uploads` | Where uploaded PDFs are stored |
| `CHROMA_DIR` | `chroma_db` | ChromaDB persistence directory |
| `SQLITE_URL` | `sqlite:///./talk2pdf.db` | SQLite connection string |

---

## Project Structure

```
talk2pdf/
├── backend/
│   ├── main.py                  # FastAPI app + lifespan
│   ├── core/
│   │   ├── config.py            # Settings (pydantic-settings)
│   │   └── database.py          # SQLAlchemy models + session
│   ├── api/routes/
│   │   ├── pdf.py               # Upload, list, delete
│   │   ├── chat.py              # RAG Q&A + history
│   │   └── notes.py             # Notes CRUD
│   ├── services/
│   │   ├── pdf_processor.py     # Extract & chunk
│   │   ├── vector_store.py      # ChromaDB + embed
│   │   └── llm.py               # GPT-4o RAG chain
│   └── models/
│       └── schemas.py           # Pydantic I/O schemas
├── frontend/
│   └── index.html               # SPA (PDF viewer + chat + notes)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── .gitignore
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, Uvicorn |
| PDF extraction | PyMuPDF (fitz) |
| Embeddings | OpenAI `text-embedding-3-small` |
| Vector store | ChromaDB (persistent, cosine) |
| LLM | OpenAI GPT-4o |
| Database | SQLite + SQLAlchemy 2 |
| Frontend | Vanilla JS, PDF.js |
| Container | Docker + Compose |

---

## Extending

- **Swap the LLM** — change `OPENAI_MODEL` to any OpenAI model, or replace `services/llm.py` with an Anthropic/Llama/Gemini client
- **Swap the embedding model** — update `OPENAI_EMBEDDING_MODEL`; make sure dimensions match your ChromaDB collection
- **Scale the vector store** — replace ChromaDB with Pinecone, Weaviate, or pgvector by rewriting `services/vector_store.py`
- **Add auth** — wrap routes with FastAPI's OAuth2/JWT middleware
- **Stream responses** — change `chat.py` to use `StreamingResponse` with OpenAI's streaming API

---

## License

MIT © 2024 — free to use, modify, and distribute.
