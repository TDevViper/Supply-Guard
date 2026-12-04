# 🚚 SupplyGuard

**AI-Powered Supply Chain Risk Monitoring, Exposure & Alerting Platform**

SupplyGuard monitors global supply-chain disruptions from live news feeds (RSS, optional NewsAPI / GDELT) or bundled sample data, classifies each headline using a local [Ollama](https://ollama.com) model with a deterministic rule-based fallback, clusters duplicate stories, tracks 7-day history in SQLite, maps supplier & route spend exposure, and dispatches watchlist alerts.

---

## 📸 Screenshots

### Landing & Live Threat Feed
![Home](screenshots/home.png)

### Risk Intelligence Dashboard
![Dashboard](screenshots/dashboard.png)

### Suppliers, Routes & Exposure
![Suppliers](screenshots/suppliers.png)

### Watchlist Alerts & History
![Alerts](screenshots/alerts.png)

---

## 🏗 System Architecture

```text
  News Sources (RSS / NewsAPI / GDELT / sample_news.json)
        │
        ▼
  Ingestion Scheduler ──► Deduplication & Clustering ──► Classifier (Ollama or Rules)
        │                                                       │
        ▼                                                       ▼
  SSE (/api/stream) ◄─────── SQLite (headlines, trends, suppliers, alerts)
        │                                                       │
        ▼                                                       ▼
  React + Vite UI (Map, Charts, Suppliers, Alerts, AI Analyst Chat)
```

---

## 🚀 Quick Start (Docker Compose — One Command)

Requirements: Docker & Docker Compose.

```bash
git clone <your-repo-url> SupplyGuard
cd SupplyGuard
cp backend/.env.example backend/.env   # optional: customize keys / alerts
docker compose up --build
```

- **App UI**: http://localhost:3000 (Nginx serves the built frontend and proxies `/api` + SSE `/api/stream` to the backend)
- **API Docs**: http://localhost:8000/docs

**Optional local LLM inside Compose:**
```bash
docker compose exec ollama ollama pull phi3:mini
```
Without Ollama pulled or running, SupplyGuard automatically falls back to its deterministic rule-based classifier and analyst chat (and clearly states `"rule-based"` in the UI).

---

## 🛠 Local Development Setup

### 1. Backend (FastAPI + SQLite)
```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env            # optional
uvicorn app.main:app --reload
```
Backend runs at `http://127.0.0.1:8000` (Swagger UI at `/docs`).

### 2. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:3000` and proxies `/api` to `http://127.0.0.1:8000`.

### 3. Verify Everything
```bash
# Backend lint + tests
cd backend && venv/bin/ruff check app scripts tests && venv/bin/pytest -v

# Frontend lint + unit tests + build + bundle size budget
cd frontend && npm run lint && npm test && npm run build && npm run check:bundle

# Smoke test all 19 endpoints against running servers
python3 scripts/smoke.py --base-url http://localhost:3000 --backend-url http://127.0.0.1:8000

# Playwright E2E suite
cd frontend && npm run test:e2e
```

---

## ⚙️ Configuration (`backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `NEWS_API_KEY` | `""` | Optional [NewsAPI](https://newsapi.org) API key |
| `NEWS_CACHE_TTL` | `300` | Source cache TTL in seconds |
| `RSS_FEEDS` | 3 shipping/logistics feeds | Comma-separated RSS/Atom URLs, or `none` |
| `ENABLE_GDELT` | `false` | Set `true` to enable GDELT DOC 2.0 queries |
| `DISABLE_LIVE_SOURCES` | `0` | Set `1` to force bundled `sample_news.json` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama server URL |
| `OLLAMA_MODEL` | `phi3:mini` | Ollama model name |
| `OLLAMA_TIMEOUT` | `60` | Ollama HTTP timeout in seconds |
| `OLLAMA_WORKERS` | `4` | Concurrent headline classification workers |
| `DATABASE_PATH` | `app/data/supplyguard.sqlite3` | SQLite file path |
| `FETCH_INTERVAL_SECONDS` | `300` | Background ingestion interval in seconds |
| `INGEST_LIMIT` | `100` | Max headlines ingested per cycle |
| `ALERT_WEBHOOK_URL` | `""` | Slack/Telegram/JSON webhook URL (secret) |
| `SMTP_HOST` / `SMTP_PORT` | `""` / `587` | SMTP server for email alerts |
| `SMTP_USER` / `SMTP_PASS` | `""` | SMTP credentials (never commit) |
| `ALERT_EMAIL_TO` | `""` | Alert recipient email address |
| `CORS_ORIGINS` | `localhost:3000,5173` | Allowed origins for direct API calls |

---

## 🔌 API Reference

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Health check |
| `GET` | `/api/status` | Active news sources, source health, and Ollama status |
| `GET` | `/api/news?limit=30` | Deduplicated headlines with `risk`, `category`, `country`, `explanation`, `cluster_id`, `source_count` |
| `GET` | `/api/risk?limit=30` | Per-country risk summary, coordinates, counts, and 0–100 pressure score |
| `GET` | `/api/trend?days=7` | Daily `high`/`medium`/`low` counts and region deltas vs yesterday |
| `GET` | `/api/changes?since=...` | Region risk transitions and new high-risk events since ISO timestamp |
| `GET` | `/api/stream` | Server-Sent Events stream pushing ingestion updates |
| `POST` | `/api/chat` | Analyst chat (`{"message": "...", "history": []}`) |
| `POST` / `GET` | `/api/feedback` | Submit or list user classification corrections |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/suppliers` | Supplier CRUD (`spend_share` validated `0..100` total) |
| `POST` | `/api/suppliers/import` | Bulk CSV supplier import with per-row error reporting |
| `POST` | `/api/suppliers/demo` | Load the 10-supplier demo portfolio |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/routes` | Shipping route & chokepoint CRUD |
| `GET` | `/api/exposure` | Portfolio high-risk spend exposure, flagged routes, and alternative regions |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/alerts/rules` | Watchlist alert rule management |
| `GET` | `/api/alerts/history` | Triggered alert delivery history |
| `POST` | `/api/alerts/evaluate` | Evaluate alert rules against new events |
| `POST` | `/api/alerts/digest` | Deliver queued daily-digest alerts |

---

## 📊 Classifier Evaluation

Measured against 120 hand-labelled headlines ([labelled.csv](backend/tests/data/labelled.csv)) using [evaluate.py](backend/scripts/evaluate.py):
- **Rule-based classifier**: `95.0%` risk accuracy, `97.5%` category accuracy, `100.0%` country accuracy (`92.5%` joint exact match), improved from the initial `84.2% / 89.2% / 97.5%` baseline and guarded by CI thresholds.
- See [reports/eval-2026-12-04.md](backend/reports/eval-2026-12-04.md) for confusion matrices and per-class precision/recall.

---

## ⚠️ Known Limitations

- **No authentication / multi-tenancy**: designed as a single-tenant local or team deployment backed by SQLite.
- **Ollama inference speed**: classifying dozens of unseen headlines via a local LLM on CPU can take tens of seconds on the first run; subsequent loads read directly from SQLite (`<20ms`) while new ingestion runs in the background.
- **Source rate limits & offline mode**: live RSS/NewsAPI/GDELT feeds require internet access and may enforce rate limits; when offline or unconfigured, SupplyGuard falls back to `backend/app/data/sample_news.json`.
- **Rule-based fallback boundaries**: keyword rules achieve `95.0%` risk accuracy on the benchmark dataset, but novel phrasing or sarcasm benefits from enabling local Ollama.

---

## 📄 License

MIT — see [LICENSE](LICENSE).
