#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Talk2PDF — push to GitHub
# Run from the talk2pdf root:  bash scripts/push_to_github.sh
# ─────────────────────────────────────────────────────────────────────────────
set -e
cd "$(dirname "$0")/.."

REPO_NAME="talk2pdf"
DESCRIPTION="Chat with any PDF — FastAPI + OpenAI GPT-4o + ChromaDB RAG pipeline"

echo "🔧 Initialising git repo..."
git init
git branch -M main

echo "📦 Staging all files..."
git add -A
git commit -m "feat: initial Talk2PDF project

- FastAPI backend with RAG pipeline (OpenAI + ChromaDB)
- PDF ingestion: PyMuPDF extraction + sliding-window chunking
- GPT-4o Q&A with page citations and multi-turn history
- Notes CRUD with page-level annotations
- Dark-mode SPA: PDF viewer + chat + notes panels
- SQLite persistence for PDFs, chat history, notes
- Docker + docker-compose support
- Comprehensive README with architecture diagram"

# ── Create GitHub repo ────────────────────────────────────────────────────────
if command -v gh &>/dev/null; then
  echo "🐙 Creating GitHub repo with gh CLI..."
  gh repo create "$REPO_NAME" \
    --public \
    --description "$DESCRIPTION" \
    --source=. \
    --remote=origin \
    --push
  echo ""
  echo "✅ Done! Your repo is live at:"
  gh repo view --json url -q .url
else
  echo ""
  echo "⚠️  GitHub CLI (gh) not found."
  echo "    Install it:  brew install gh  then re-run this script."
  echo ""
  echo "    — OR — create the repo manually on github.com then run:"
  echo "    git remote add origin https://github.com/YOUR_USERNAME/$REPO_NAME.git"
  echo "    git push -u origin main"
fi
