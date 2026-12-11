# ResearchMate AI 🔬

> An AI-powered scientific research paper assistant that allows researchers and students to upload research papers in PDF format, explore metadata, ask questions, and derive grounded answers with verifiable page citations.

---

## 🧭 Project Roadmap & Stages

- **Stage 1 (Complete):** Project architecture, FastAPI backend service, PDF upload & validation engine with PyMuPDF, metadata extraction, responsive dark-mode React + Vite frontend dashboard, health check probes, and paper library management.
- **Stage 2 (Complete):** Page-by-page text extraction, overlapping chunking with 1-indexed page preservation, Sentence Transformers embeddings (`all-MiniLM-L6-v2`), isolated per-paper FAISS vector indexes, local Ollama orchestration (`qwen2.5:3b`), grounded chat API with verifiable page-level citations & excerpts, index deletion cleanup, and frontend indexing controls.
- **Stage 3 (Upcoming):** Multi-paper synthesis, academic search API integration (arXiv, PubMed), and structured citation export (BibTeX, APA).

---

## 🏗️ Architecture & File Structure

```text
researchmate-ai/
├── .gitignore                      # Git ignore rules for Python, Node, & environment files
├── README.md                       # Complete documentation and setup guide
│
├── backend/                        # Python + FastAPI backend service
│   ├── .env                        # Local backend environment configuration
│   ├── .env.example                # Example backend configuration template
│   ├── requirements.txt            # Python dependencies (FastAPI, PyMuPDF, etc.)
│   ├── run.py                      # Development server runner script
│   ├── uploads/                    # Local storage for validated research papers
│   ├── tests/                      # Automated test suite
│   │   ├── conftest.py             # TestClient fixtures
│   │   ├── test_health.py          # Probes for /health and /api/health
│   │   └── test_papers.py          # PDF validation, upload, and deletion tests
│   └── app/
│       ├── __init__.py             # Backend package version
│       ├── main.py                 # FastAPI application, CORS, error handlers
│       ├── core/
│       │   ├── __init__.py
│       │   └── config.py           # Pydantic Settings (upload limits, CORS)
│       ├── schemas/
│       │   ├── __init__.py
│       │   └── paper.py            # Pydantic models (Health, Metadata, Upload)
│       ├── services/
│       │   ├── __init__.py
│       │   └── pdf_service.py      # PyMuPDF parser, magic bytes check, storage
│       └── api/
│           ├── __init__.py
│           ├── routes.py           # Master router aggregator
│           └── v1/
│               ├── __init__.py
│               ├── health.py       # GET /api/v1/health
│               └── papers.py       # POST /api/v1/papers/upload, GET/DELETE papers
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
            ├── PaperLibrary.jsx    # Uploaded paper list, empty states, deletion
            ├── ChatInterface.jsx   # Q&A assistant workspace & citations preview
            └── Toast.jsx           # Floating system notifications
```

---

## ⚡ Quick Start: Exact Commands to Run

### Prerequisites
- **Python**: 3.10+ (Tested up to Python 3.14)
- **Node.js**: v18+ (Tested on Node v24)
- **npm**: v9+

---

### Step 1: Start the Backend (FastAPI)

1. Open a terminal and navigate to the `backend/` directory:
   ```bash
   cd backend
   ```

2. Create and activate a Python virtual environment:
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment settings:
   ```bash
   # Copy example configuration if .env does not exist:
   cp .env.example .env
   ```

5. Launch the backend server:
   ```bash
   python run.py
   ```
   *The backend will be live at: [http://127.0.0.1:8000](http://127.0.0.1:8000)*  
   *Interactive Swagger API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)*

---

### Step 2: Start the Frontend (React + Vite)

1. Open a second terminal window and navigate to `frontend/`:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Configure environment settings:
   ```bash
   # Verify frontend points to your backend URL:
   cp .env.example .env
   ```

4. Launch the frontend development server:
   ```bash
   npm run dev
   ```
   *The dashboard will be live at: [http://localhost:5173](http://localhost:5173)*

---

## 🧪 Running Automated Tests & Checks

### Backend Test Suite (Pytest)
From the `backend/` directory with virtualenv active:
```bash
pytest tests -v
```
**Test Coverage:**
- `test_root_endpoint`: Verifies API index.
- `test_health_endpoints`: Tests `/health`, `/api/health`, and `/api/v1/health`.
- `test_upload_valid_pdf`: Creates an in-memory PDF with PyMuPDF, tests upload, page count, and title extraction.
- `test_reject_non_pdf_extension`: Rejects files like `.txt` or `.png` with HTTP 400.
- `test_reject_fake_pdf_header`: Validates `%PDF-` magic bytes header to prevent spoofed files.
- `test_reject_empty_file`: Validates zero-byte file rejection.
- `test_list_and_delete_papers`: Tests upload, listing from library, retrieving by ID, and deletion.

### Frontend Production Build Check
From the `frontend/` directory:
```bash
npm run build
```

---

## 🛡️ Security & Validation Features

1. **Magic Bytes Validation:** Uploaded files are checked for the `%PDF-` binary signature, preventing spoofed files with `.pdf` extensions.
2. **Configurable File Size Limit:** Enforced on both client and backend using `MAX_UPLOAD_SIZE_MB` (default 15 MB). Requests exceeding this limit receive HTTP 413.
3. **Collision-Safe Local Storage:** Stored files receive UUID prefixes to prevent filename collisions and path traversal attempts.
4. **No Hardcoded Secrets:** Settings are loaded dynamically via `pydantic-settings` from environment variables.
5. **CORS Safe:** Allowed origins are configurable via `CORS_ORIGINS` in `.env`.

---

## 🔮 Next Step: Stage 2 Preview
In the next phase, we will:
1. Extract page-level text and semantic chunks using PyMuPDF.
2. Create vector embeddings using `sentence-transformers/all-MiniLM-L6-v2`.
3. Construct an in-memory `FAISS` index for cosine similarity retrieval.
4. Integrate a local `Ollama` client (e.g., `llama3` or `mistral`) behind a clean, provider-agnostic interface.
