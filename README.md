# ProductPulse AI

**Outcome-Aware Persistent Memory for Product Decision Intelligence** — built for HackWithHyderabad 4.0.

## Architecture

* **Frontend (`frontend/`)**: React + Vite + Tailwind CSS + shadcn/ui + Recharts + Axios (Vercel-ready)
* **Backend (`backend/`)**: Python + FastAPI + Pydantic (Render-ready)
* **AI & Persistent Memory**: Groq API (`openai/gpt-oss-120b`) + Hindsight Cloud (`retain`, `recall`, `reflect`)
* **Database**: MongoDB (`pymongo`)

## Core Features

1. **Overview Dashboard (`/`)**: 90-day Sentiment Timeline with product release markers (`v2.1.0`–`v2.5.0`), Week-over-Week deltas, Emerging Issue Radar, Cross-Channel distribution, and Live Hindsight Agent Activity (`memory_events`).
2. **Customer Feedback Inbox (`/inbox`)**: Single-item Groq Aspect-Based Sentiment Analysis (ABSA) + Hindsight `retain`, search/sentiment/source filters, and **Drag-and-Drop CSV / JSON Bulk Import** (with sample CSV download & row preview).
3. **Aspect Analytics (`/analytics`)**: Date-filtered aspect polarity breakdown, weekly sentiment trend, and Aspect Health Matrix.
4. **Hindsight Memory Explorer (`/memory`)**: Direct `recall` and `reflect` queries against Hindsight Cloud with latency readout and operation trace log.
5. **Decision & Outcome Tracker (`/decisions`)**:
   * **Historical Failure Prevention Engine (`POST /api/decisions/validate`)**: Checks Hindsight memory for past failed/reverted decisions before finalizing a new decision, citing genuine retrieved evidence and offering a grounded alternative + manager override.
   * **Before/After Impact Analyzer (`GET /api/decisions/{id}/impact`)**: Compares feedback sentiment and complaint rates before and after an intervention date (with sample counts and non-causation disclaimer).
   * **Outcome Retention**: Records `successful`, `partially_successful`, and `unsuccessful` outcomes and lessons learned into Hindsight.
6. **AI Product Assistant & Memory ON/OFF Compare (`/assistant`)**: Progressive side-by-side comparison using identical model, temperature, and live analytics, contrasting stateless advice (Memory OFF) against Hindsight-grounded advice (Memory ON) with referenced decisions, unsuccessful approaches, and supporting feedback IDs.

## Measured Live Performance Benchmarks

Measured against live MongoDB Atlas, Groq (`openai/gpt-oss-120b`), and Hindsight Cloud:

| Endpoint | Before Optimization | After Optimization |
| :--- | :---: | :---: |
| `POST /api/memory/recall` | 17,866 ms | **2,095 ms** |
| `POST /api/memory/reflect` | 15,304 ms | **7,246 ms** |
| `GET /api/analytics/emerging` (Cold / Cached) | 38,213 ms | **2,313 ms / 2 ms** |
| `POST /api/decisions/validate` | 30,405 ms | **10,958 ms** |
| `POST /api/assistant/compare` | 86,973 ms | **13,771 ms** |

## Local Setup

### 1. Backend
```bash
cd backend
cp .env.example .env
# Fill in MONGODB_URI, GROQ_API_KEY, and HINDSIGHT_API_KEY in .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run backend tests:
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 2. Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Build for production:
```bash
cd frontend
npm run build
```

## Deployment (Render + Vercel)

* **Render (Backend — `backend/render.yaml`):**
  * Build: `pip install -r requirements.txt`
  * Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  * Set `ENVIRONMENT=production`, `MONGODB_URI`, `MONGODB_DB_NAME`, `GROQ_API_KEY`, `GROQ_MODEL`, `HINDSIGHT_API_KEY`, `HINDSIGHT_BASE_URL`, `HINDSIGHT_BANK_ID`, `CORS_ORIGINS`, and `ADMIN_SEED_TOKEN`.
* **Vercel (Frontend — `frontend/vercel.json`):**
  * Root Directory: `frontend`, Build Command: `npm run build`, Output Directory: `dist`
  * Set `VITE_API_BASE_URL` to your Render backend URL.

## Known Limitations

* No user authentication/RBAC in the MVP.
* Automated bulk seeding (`POST /api/feedback/seed`) uses `retain_async=True` for fast execution; Hindsight indexes those episodes asynchronously over a few seconds.
* In-memory rate limiting and 60s analytics cache are single-process (designed for a single Render web service instance).
