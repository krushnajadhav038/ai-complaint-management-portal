# VoiceResolve AI — Complaint Management Portal

An end-to-end **AI-Powered Complaint Management Portal** where users upload voice recordings or customer call recordings (or record directly in the browser), and an AI pipeline automatically transcribes the audio, analyzes the complaint, classifies it, and routes it to an Admin Dashboard for triage and resolution.

## Features

### Voice Upload & AI Analysis Pipeline
- Upload audio files (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.webm`, `.flac`, `.mp4`, `.mpeg`, `.mpga`, up to 25 MB) via drag-and-drop or file picker.
- Optional **in-browser microphone recording** (`MediaRecorder` API) with live duration timer and playback preview.
- **Speech-to-Text Transcription** via pluggable Whisper / STT backends:
  - **OpenAI Whisper** (`whisper-1`, default)
  - **Groq Whisper** (`whisper-large-v3-turbo`)
  - **Google Gemini** (`gemini-2.5-flash` native audio transcription)
  - **Local `faster-whisper`** (offline/self-hosted option)
- **Structured LLM Complaint Analysis** extracting:
  - **Product** (normalized product name)
  - **Complaint Category** (strictly mapped to):
    - `Late Delivery`
    - `Product Bug`
    - `Manufacturing Issue`
    - `Invoice Issue`
    - `Assembling Issue`
  - **Complaint Summary** (concise 1–3 sentence overview)
  - **Priority** (`Low`, `Medium`, or `High`) with priority rationale

### Admin Dashboard (`/admin`)
- View all submitted complaints with KPI summary cards and category/priority charts.
- **Automatically sorted by Product and Complaint Category** by default (`product ASC, category ASC`), with sorting options for Priority, Date Submitted, and Status.
- Switch between **Table View** and **Grouped View** (`Product → Complaint Category`).
- Filter by **Priority**, **Date Range**, **Product**, **Category**, **Status**, and free-text **Search**.
- Play **original audio recordings** inline with seekable HTTP Range streaming and inspect/copy full transcripts.
- Update complaint **Status** (`Pending`, `In Progress`, `Resolved`) and save internal **Admin Notes** directly from the table, slide-over drawer, or dedicated detail page (`/complaints/[id]`).
- Delete complaint records (cleanly removes database row and stored audio file).

## Tech Stack

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Recharts, Lucide Icons
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2 (async), Alembic migrations, Pydantic v2
- **Speech-to-Text:** OpenAI Whisper / Groq Whisper / Gemini / local `faster-whisper`
- **AI Analysis:** OpenAI (`gpt-4o-mini`) / Groq (`llama-3.3-70b-versatile`) / Google Gemini (`gemini-2.5-flash`)
- **Database:** PostgreSQL 16 (`asyncpg`)
- **DevOps:** Docker Compose, GitHub Actions CI (`ruff`, `pytest`, `tsc`, `eslint`, `next build`)

## Project Structure

```text
.
├── backend/
│   ├── alembic/                 # Database migrations
│   ├── app/
│   │   ├── api/routes/          # Health, complaints (upload/list/audio/status/stats), products
│   │   ├── core/                # Config, async DB engine, secure audio storage
│   │   ├── models/              # SQLAlchemy Complaint model & enums
│   │   ├── schemas/             # Pydantic API & AI structured output schemas
│   │   ├── services/            # STT, LLM analysis, pipeline orchestration, queries
│   │   └── main.py              # FastAPI app entrypoint
│   ├── tests/                   # Pytest unit & API integration tests
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/                 # /, /admin, /complaints/[id]
│   │   ├── components/          # Uploader, AdminDashboard, Drawer, Charts, Badges
│   │   └── lib/                 # Typed API client, shared types, formatting helpers
│   ├── Dockerfile
│   ├── package.json
│   └── .env.example
├── .github/workflows/ci.yml
├── docker-compose.yml
└── .env.example
```

## Quick Start with Docker Compose

1. Copy the root environment file and set your AI API key:
   ```bash
   cp .env.example .env
   ```
   Set at least one provider key matching `STT_PROVIDER` and `LLM_PROVIDER`:
   - Default OpenAI setup: set `OPENAI_API_KEY`
   - Groq setup: set `STT_PROVIDER=groq`, `LLM_PROVIDER=groq`, and `GROQ_API_KEY`
   - Gemini setup: set `STT_PROVIDER=gemini`, `LLM_PROVIDER=gemini`, and `GEMINI_API_KEY`

2. Start PostgreSQL, FastAPI backend, and Next.js frontend:
   ```bash
   docker compose up --build
   ```

3. Open the app:
   - **Submit Complaint Portal:** http://localhost:3000
   - **Admin Dashboard:** http://localhost:3000/admin
   - **FastAPI Swagger Docs:** http://localhost:8000/docs
   - **Health & AI Status Check:** http://localhost:8000/api/health

## Local Development Setup (Without Docker)

### 1. Backend (FastAPI + PostgreSQL)

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` with your PostgreSQL `DATABASE_URL` and AI provider API key, then run migrations and start the server:

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

*(Optional offline Whisper)*: To run transcription locally instead of using an API, install `ffmpeg` and run:
```bash
pip install -r requirements-local-whisper.txt
```
and set `STT_PROVIDER=local_whisper` in `backend/.env`.

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:3000.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Database connectivity and AI/STT provider configuration status |
| `POST` | `/api/complaints/upload` | Upload audio (`multipart/form-data`), transcribe, analyze with LLM, and persist |
| `GET` | `/api/complaints` | List complaints (default sort: `product_category` ASC) with filters & search |
| `GET` | `/api/complaints/stats` | Aggregated counts by status, priority, category, and top products |
| `GET` | `/api/complaints/{id}` | Retrieve a single complaint record |
| `GET` | `/api/complaints/{id}/audio` | Stream original audio recording with HTTP `Range` support |
| `PATCH` | `/api/complaints/{id}/status` | Update status (`Pending`, `In Progress`, `Resolved`) and admin notes |
| `DELETE` | `/api/complaints/{id}` | Delete complaint record and its stored audio file |
| `GET` | `/api/products` | List distinct identified product names for filter dropdowns |

### Query Parameters for `GET /api/complaints`
- `product` — exact case-insensitive product match
- `category` — `Late Delivery`, `Product Bug`, `Manufacturing Issue`, `Invoice Issue`, `Assembling Issue`
- `priority` — `Low`, `Medium`, `High`
- `status` — `Pending`, `In Progress`, `Resolved`
- `date_from` / `date_to` — ISO date (`YYYY-MM-DD`)
- `search` — substring match across product, summary, transcript, customer name, and order reference
- `sort_by` — `product_category` (default), `product`, `category`, `priority`, `created_at`, `status`
- `sort_order` — `asc` (default) or `desc`
- `page` / `page_size` — pagination controls

## Testing & Linting

### Backend
```bash
cd backend
ruff check app tests
pytest -v
```

### Frontend
```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```
