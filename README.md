# ResearchMate AI 🔬

> An AI-powered scientific research paper assistant that allows researchers and students to upload research papers in PDF format, explore metadata, ask questions, and derive grounded answers with verifiable page citations.

---

## 🧭 Project Roadmap & Stages

- **Stage 1 (Complete):** Project architecture, FastAPI backend service, PDF upload & validation engine with PyMuPDF, metadata extraction, responsive dark-mode React + Vite frontend dashboard, health check probes, and paper library management.
- **Stage 2 (Complete):** Page-by-page text extraction, overlapping chunking with 1-indexed page preservation, Sentence Transformers embeddings (`all-MiniLM-L6-v2`), cross-encoder reranking (`ms-marco-MiniLM-L-2-v2`), isolated per-paper FAISS vector indexes, local Ollama orchestration (`qwen2.5:3b`), grounded chat API with verifiable page-level citations & excerpts, index deletion cleanup, and frontend indexing controls.
- **Stage 3 (Upcoming):** Multi-paper synthesis, academic search API integration (arXiv, PubMed), and structured citation export (BibTeX, APA).

---

## 🏗️ Architecture & File Structure

```text
researchmate-ai/
├── .gitignore                      # Git ignore rules for Python, Node, indexes & environment files
├── README.md                       # Complete documentation and setup guide
│
├── backend/                        # Python + FastAPI backend service
│   ├── .env                        # Local backend environment configuration
│   ├── .env.example                # Example backend configuration template
│   ├── requirements.txt            # Python dependencies (FastAPI, PyMuPDF, FAISS, etc.)
│   ├── run.py                      # Development server runner script
│   ├── uploads/                    # Local storage for validated research papers
│   ├── indexes/                    # Local storage for per-paper FAISS indexes & chunks
│   ├── tests/                      # Automated test suite
│   │   ├── conftest.py             # TestClient fixtures
│   │   ├── test_health.py          # Probes for /health and /api/health
│   │   ├── test_papers.py          # PDF validation, upload, and deletion tests
│   │   └── test_rag.py             # Chunking, FAISS isolation, reranking & RAG chat tests
│   └── app/
│       ├── __init__.py             # Backend package version
│       ├── main.py                 # FastAPI application, CORS, error handlers
│       ├── core/
│       │   ├── __init__.py
│       │   └── config.py           # Pydantic Settings (upload limits, CORS, Ollama config)
│       ├── schemas/
│       │   ├── __init__.py
│       │   └── paper.py            # Pydantic models (Health, Metadata, Upload, Chat)
│       ├── services/
│       │   ├── __init__.py
│       │   ├── pdf_service.py      # PyMuPDF parser, magic bytes check, storage
│       │   └── vector_store.py     # Embeddings, FAISS indexing, cross-encoder reranker
│       └── api/
│           ├── __init__.py
│           ├── routes.py           # Master router aggregator
│           └── v1/
│               ├── __init__.py
│               ├── health.py       # GET /api/v1/health
│               └── papers.py       # POST /api/v1/papers/upload, indexing, chat, GET/DELETE papers
│
└── frontend/                       # React + Vite + Vanilla CSS modern frontend
    ├── .env                        # Local frontend environment variables
    ├── .env.example                # Example frontend environment template
    ├── package.json                # Frontend dependencies (React, Lucide icons)
    ├── vite.config.js              # Vite configuration
    ├── index.html                  # HTML shell with Google Fonts & SEO tags
    └── src/
        ├── main.jsx                # React DOM root entry
        ├── App.jsx                 # Main state coordinator & dashboard layout
        ├── index.css               # Design system (dark theme, glassmorphism)
        ├── api/
        │   └── client.js           # Centralized API fetch client
        └── components/
            ├── Header.jsx          # Navbar with live health pill & metrics
            ├── PaperUpload.jsx     # Drag-and-drop uploader with validation
            ├── PaperLibrary.jsx    # Uploaded paper list, indexing status, deletion
            ├── ChatInterface.jsx   # Q&A assistant workspace & citations preview
            └── Toast.jsx           # Floating system notifications

⚡ Quick Start: Exact Commands to Run
Prerequisites
Python: 3.10+ (Tested up to Python 3.14)

Node.js: v18+ (Tested on Node v24)

npm: v9+

Ollama: Installed locally with qwen2.5:3b pulled (ollama pull qwen2.5:3b)

Step 1: Start the Backend (FastAPI)
Open a terminal and navigate to the backend/ directory:

Bash
cd backend
Create and activate a Python virtual environment:

Windows (PowerShell):

PowerShell
python -m venv venv
.\venv\Scripts\Activate.ps1
Linux / macOS:

Bash
python3 -m venv venv
source venv/bin/activate
Install dependencies:

Bash
pip install -r requirements.txt
Configure environment settings:

Bash
# Copy example configuration if .env does not exist:
cp .env.example .env
Launch the backend server:

Bash
python run.py
The backend will be live at: http://127.0.0.1:8000

Interactive Swagger API documentation: http://127.0.0.1:8000/docs

Step 2: Start the Frontend (React + Vite)
Open a second terminal window and navigate to frontend/:

Bash
cd frontend
Install dependencies:

Bash
npm install
Configure environment settings:

Bash
# Verify frontend points to your backend URL:
cp .env.example .env
Launch the frontend development server:

Bash
npm run dev
The dashboard will be live at: http://localhost:5173

🧪 Running Automated Tests & Checks
Backend Test Suite (Pytest)
From the backend/ directory with virtualenv active:

Bash
pytest tests -v
Test Coverage:

test_root_endpoint: Verifies API index.

test_health_endpoints: Tests /health, /api/health, and /api/v1/health.

test_upload_valid_pdf: Creates an in-memory PDF with PyMuPDF, tests upload, page count, and title extraction.

test_reject_non_pdf_extension: Rejects files like .txt or .png with HTTP 400.

test_reject_fake_pdf_header: Validates %PDF- magic bytes header to prevent spoofed files.

test_reject_empty_file: Validates zero-byte file rejection.

test_list_and_delete_papers: Tests upload, listing from library, retrieving by ID, and deletion.

test_rag.py: Verifies page-aware chunking, per-paper FAISS index persistence and isolation, index deletion cleanup, cross-encoder reranking, and grounded Q&A citations.

Frontend Lint & Production Build Check
From the frontend/ directory:

Bash
npm run lint
npm run build
🛡️ Security & Validation Features
Magic Bytes Validation: Uploaded files are checked for the %PDF- binary signature, preventing spoofed files with .pdf extensions.

Configurable File Size Limit: Enforced on both client and backend using MAX_UPLOAD_SIZE_MB (default 10 MB in config.py, overridable via .env). Requests exceeding this limit receive HTTP 413.

Collision-Safe Local Storage: Stored files receive UUID prefixes to prevent filename collisions and path traversal attempts.

No Hardcoded Secrets: Settings are loaded dynamically via pydantic-settings from environment variables.

CORS Safe: Allowed origins are configurable via CORS_ORIGINS in .env.
