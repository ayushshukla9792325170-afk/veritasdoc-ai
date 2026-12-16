# VeritasDoc AI — PS3 Document Intelligence & Traceable Summarization System

A full-stack AI-powered document intelligence platform engineered to ingest, OCR, index, summarize, compare, and interrogate **1,000+ page document collections** with **strict page-level source provenance**.

Every factual claim, summary bullet, detected contradiction, and QA answer is anchored to its source document and exact page number—with click-through inspection in an integrated PDF.js + extracted-text viewer.

---

## Problem Statement

Traditional RAG and chunk-and-summarize pipelines retrieve only a few top chunks or compress fixed-size text windows without preserving document structure. As a result, they routinely:
- Drop critical numerical values, budgets, percentages, and deadlines.
- Miss legal exceptions, waivers, and conditional clauses.
- Fail to detect cross-document contradictions across hundreds of pages.
- Fabricate claims or omit page-level citations.

## Proposed Solution

VeritasDoc AI implements an end-to-end **page-aware intelligence pipeline**:
1. **Parallel Multi-Format Ingestion**: Concurrent processing of PDFs (digital & scanned), DOCX, TXT, and CSV files with SHA-256 duplicate document and page-hash duplicate detection.
2. **Page-Aware Extraction & OCR**: Preserves exact 1-indexed page boundaries, section headings, extracted tables (`pdfplumber` + `pypdfium2`), and runs automatic ONNX/Tesseract OCR on scanned PDF pages.
3. **Structured Fact Extraction**: Extracts and normalizes monetary amounts, percentages, dates/deadlines, numerical limits, obligations, exceptions, conditions, and organizations per page.
4. **Hybrid Search Engine**: Combines **BM25** full-text ranking, **dense vector semantic search** (FAISS / NumPy cosine index), and **Reciprocal Rank Fusion (RRF)** with exact-phrase & numeric boosting plus transparent match explanations.
5. **Hierarchical Map-Reduce Summarization**: Page summaries → Document summaries → 9 Collection-level views (`Executive Summary`, `Detailed Summary`, `Document-wise Summary`, `Key Facts & Figures`, `Important Dates & Deadlines`, `Exceptions & Conditions`, `Risks & Obligations`, `Conflicting Information`, `Unanswered Questions`).
6. **Cross-Document Contradiction Detection**: Aligns facts across documents, avoids false positives from distinct reporting periods (`FY2024` vs `FY2025`), and classifies discrepancies (`Direct contradiction`, `Numerical discrepancy`, `Date inconsistency`, `Different versions of information`, `Potential inconsistency requiring human review`) for human review.
7. **Evidence-Grounded QA (Ask AI)**: Hybrid retrieval + follow-up context + strict insufficient-evidence gating (`"Insufficient evidence found in the uploaded documents."`) + prompt-injection sanitization.
8. **Mandatory Baseline Evaluation**: Executes both the basic **Chunk-and-Summarize Baseline** and the **Proposed PS3 System** on the same dataset and measures real retention, citation, contradiction, latency, and QA accuracy metrics.

---

## Architecture Diagrams

### System Architecture
```mermaid
flowchart TB
    UI["React + TypeScript + Tailwind + PDF.js Frontend (8 Pages)"] --> API["FastAPI REST & SSE API"]
    API --> SEC["Security & Validation (Magic Bytes, Size Limits, Prompt-Injection Sanitizer)"]
    API --> ORCH["Parallel Worker Orchestrator (ThreadPool / Celery + Redis)"]
    ORCH --> EXT["Page-Aware Extractor (PDFium + pdfplumber + python-docx)"]
    EXT --> OCR["OCR Engine (RapidOCR ONNX / Tesseract)"]
    EXT --> FACT["Structured Fact Extractor (Money, Dates, Limits, Exceptions)"]
    EXT --> EMB["Embedding Cache & Hybrid Index (BM25 + FAISS/NumPy + RRF)"]
    FACT --> CONTRA["Cross-Document Contradiction Detector"]
    FACT --> SUM["Hierarchical Map-Reduce Summarizer (9 Views)"]
    EMB --> QA["Evidence-Grounded QA & Streaming Service"]
    API --> DB[("PostgreSQL / SQLite Metadata & Facts")]
    ORCH --> STORE[("Local / Cloud Storage Abstraction")]
```

### Data & Processing Pipeline Flow
```mermaid
flowchart LR
    U["Upload (PDF/DOCX/TXT/CSV)"] --> V["Validate & SHA-256 Dedup"]
    V --> P["Parallel Workers"]
    P --> E["Page & Table Extraction"]
    E -->|Low text| O["Page OCR"]
    E -->|Digital text| F["Fact Extraction"]
    O --> F
    F --> I["BM25 + Dense Vector Index"]
    I --> S["Map-Reduce Summaries"]
    F --> C["Contradiction Scan"]
    I --> Q["Hybrid Search & Ask AI"]
    S --> CITE["Clickable Page Citations (PDF.js)"]
    C --> CITE
    Q --> CITE
```

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS v4, Recharts, PDF.js (`pdfjs-dist`), Lucide Icons |
| **Backend** | Python 3.12/3.14, FastAPI, Pydantic v2, SQLAlchemy 2.0, Uvicorn |
| **Background Workers** | ThreadPoolExecutor (default local) or Celery + Redis (`USE_CELERY=true`) |
| **Extraction & OCR** | `pypdfium2`, `pdfplumber`, `python-docx`, `rapidocr-onnxruntime`, `pytesseract`, `Pillow` |
| **Search & NLP** | `rank-bm25`, `numpy` / `faiss-cpu` dense embeddings, Reciprocal Rank Fusion (RRF) |
| **LLM Providers** | Configurable (`local-synthesizer` zero-key default, Google Gemini, OpenAI, Ollama) |
| **Database** | PostgreSQL (`psycopg`) or SQLite (local zero-config default) |

---

## Project Structure

```text
document-intelligence/
├── frontend/
│   ├── src/
│   │   ├── components/       # Layout, PdfViewerModal (PDF.js), CitationChip, StatCard, StatusBadge
│   │   ├── pages/            # Landing, Dashboard, Documents, Summaries, AskAI, Contradictions, Search, Evaluation
│   │   ├── services/         # Typed REST + SSE streaming API client
│   │   └── types/            # TypeScript interfaces
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routers (collections, documents, jobs, search, summaries, chat, contradictions, facts, analytics)
│   │   ├── core/             # Settings, logging, upload validation & prompt-injection defense
│   │   ├── database/         # SQLAlchemy engine & session management
│   │   ├── models/           # Relational ORM models with page provenance
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # ingestion, extraction, ocr, embeddings, retrieval, summarization, fact_extraction, contradiction_detection, question_answering, evaluation, llm
│   │   └── workers/          # Parallel task runner & Celery worker
│   ├── tests/                # Comprehensive pytest suite (10 test modules including 1,000+ page scale)
│   └── requirements.txt
├── scripts/                  # generate_test_dataset.py, download_dataset.py, run_evaluation.py
├── docker/                   # backend.Dockerfile, frontend.Dockerfile, nginx.conf
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Environment Variables

Copy `.env.example` to `.env` and configure as needed (works out of the box with zero paid API keys using `local-synthesizer`):

- `DATABASE_URL`: `sqlite:///./data/doc_intelligence.db` (default) or `postgresql+psycopg://postgres:postgres@localhost:5432/doc_intelligence`
- `USE_CELERY`: `false` (built-in parallel ThreadPool) or `true` (Celery + Redis)
- `REDIS_URL`: `redis://localhost:6379/0`
- `MAX_PARALLEL_WORKERS`: `4`
- `MAX_UPLOAD_SIZE_MB`: `200`
- `OCR_ENGINE`: `auto` (`rapidocr` with `tesseract` fallback), `rapidocr`, `tesseract`, or `off`
- `LLM_PROVIDER`: `auto`, `gemini`, `openai`, `ollama`, or `local-synthesizer`
- `GEMINI_API_KEY`, `OPENAI_API_KEY`, `OLLAMA_BASE_URL`
- `QA_RESPONSE_TIME_TARGET_SECONDS`: `30.0`

---

## Local Setup & Running

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
# On Windows with Smart App Control / WDAC, set: set DISABLE_SQLALCHEMY_CEXT=1
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive API docs are available at `http://localhost:8000/docs`.

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Docker Compose (Production-like Stack)
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/docs`

---

## Demo Dataset (1,050+ Pages) & Evaluation

Generate the clearly labelled synthetic 1,060-page multi-document dataset (includes normal PDFs, tables, a 4-page scanned image-only PDF for OCR, DOCX, CSV, TXT, and deliberate contradictions):
```bash
python scripts/download_dataset.py
```

Run the end-to-end 1,060-page ingestion, QA, and Baseline vs Proposed evaluation script:
```bash
python scripts/run_evaluation.py
```

---

## Running the Test Suite

```bash
cd backend
pytest -v tests/
```

---

## REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/collections` | List all collections with document & page counts |
| `POST` | `/api/collections` | Create a new document collection |
| `POST` | `/api/documents/upload` | Multi-file upload + parallel background processing |
| `GET` | `/api/documents` | List/filter documents in a collection |
| `GET` | `/api/documents/{id}` | Get document metadata and extracted page records |
| `GET` | `/api/documents/{id}/file` | Stream original document for PDF.js page viewer |
| `POST` | `/api/documents/{id}/process` | Reprocess a document |
| `DELETE` | `/api/documents/{id}` | Delete a document and invalidate collection index |
| `GET` | `/api/jobs/{id}` | Query background job progress and retries |
| `POST` | `/api/search` | Hybrid (`BM25 + Vector + RRF`), keyword, or semantic search |
| `POST` | `/api/summaries/generate` | Run hierarchical map-reduce summarization (9 views) |
| `GET` | `/api/summaries/{collection_id}` | Retrieve generated collection & document summaries |
| `POST` | `/api/chat/ask` | Evidence-grounded QA with inline page citations |
| `POST` | `/api/chat/ask/stream` | SSE streaming Ask AI endpoint |
| `GET` | `/api/chat/history` | Retrieve conversation history |
| `GET` | `/api/contradictions` | List detected cross-document contradictions |
| `PATCH` | `/api/contradictions/{id}/review` | Mark contradiction as Confirmed, Dismissed, or Needs Review |
| `GET` | `/api/facts` | Query extracted structured facts |
| `GET` | `/api/analytics` | Live telemetry & latest evaluation run |
| `POST` | `/api/analytics/evaluate` | Execute Baseline vs Proposed comparison benchmark |

---

## Known Limitations

- Local zero-key synthesis (`local-synthesizer`) uses extractive NLP and structured-fact aggregation rather than abstractive LLM prose; configuring `GEMINI_API_KEY`, `OPENAI_API_KEY`, or a local `Ollama` model enables abstractive grounded synthesis while preserving the exact same page-citation pipeline.
- Cross-document contradiction detection pairs facts via normalized metric/entity overlap and reporting-period guards; nuanced semantic paraphrases without shared domain terms benefit from human review in the Contradictions workspace.
- In local development without Redis, parallel execution uses a bounded `ThreadPoolExecutor`; for multi-node distributed queues, enable `USE_CELERY=true` with Redis.
