# Changelog

## v1.0.0 — 2026-12-04

### Added
- **Packaging & Release (Module 9)**:
  - Multi-stage `frontend/Dockerfile` (`nginx` proxy + SSE buffering disabled) and `backend/Dockerfile`, plus `docker-compose.yml` including Ollama, health checks, and persistent volumes.
  - End-to-end `scripts/smoke.py` check covering all 19 frontend and API endpoints, plus CI container smoke job.
  - Real screenshots, updated `README.md` with configuration/API tables and known limitations, `LICENSE` (MIT), and `CONTRIBUTING.md`.
- **Performance & UX (Module 8)**:
  - Replaced 30-second polling with Server-Sent Events (`GET /api/stream`).
  - Route & component code splitting (`React.lazy`), reducing entry JS bundle from `779.15 kB` to `168.41 kB` (`55.26 kB` gzip) with CI bundle budget enforcement (`check:bundle`).
  - Bidirectional map ↔ feed interaction, responsive mobile/tablet layouts, accessibility improvements (`100` Lighthouse Accessibility), article source links, and Playwright E2E suite.
- **Alerts & Watchlists (Module 7)**:
  - Watchlist alert rules by region, supplier, minimum risk, and category (`alert_rules`, `alert_history`, `alert_state` SQLite migration v5).
  - Event deduplication, per-rule cooldowns, daily digest batching, and `.env`-configured webhook/SMTP delivery with sanitized retries.
  - `/alerts` watchlist & history UI page.
- **Your Supply Chain (Module 6)**:
  - Suppliers & shipping routes CRUD API + CSV bulk import + 10-supplier demo dataset (`demo_suppliers.csv`).
  - Portfolio spend exposure scoring, Suez/Panama/Hormuz/Malacca chokepoint route flagging, lower-risk region alternatives, map supplier pins, and `/suppliers` UI page.
- **Classifier Quality & Explainability (Module 5)**:
  - Hand-labelled 120-headline evaluation dataset (`backend/tests/data/labelled.csv`), `backend/scripts/evaluate.py`, and CI accuracy regression gate (`95.0%` risk, `97.5%` category, `100.0%` country).
  - Non-empty `explanation` field on all classifications, inline UI `"Why:"` breakdown, and `"Wrong rating?"` feedback storage (`POST /api/feedback`).
- **Multi-Source Ingestion & Deduplication (Module 4)**:
  - Pluggable `Source` adapters (`SampleSource`, `NewsAPISource`, `RSSSource`, `GDELTSource`) with independent error isolation, caching, rate limits, and `/api/status` reporting.
  - Title normalization and similarity clustering (`cluster_id`, `source_count` badge).
- **Real Trends & Change Detection (Module 3)**:
  - `GET /api/trend` and `GET /api/changes` endpoints backed by SQLite history.
  - 7-day trend chart (honest `"Collecting data…"` state under 2 days), stat-card deltas vs yesterday, and `"What Changed"` panel.
- **SQLite Persistence (Module 2)**:
  - Versioned SQLite migrations (`schema_version`), deduplicated headline storage, and background ingestion scheduler.
- **Test Foundation & CI (Module 1)**:
  - `pytest`, `httpx`, `ruff`, `fake_ollama` fixture, Vitest + React Testing Library, ESLint, and GitHub Actions CI.
- **Baseline Setup (Module 0)**:
  - Python 3.9 annotation compatibility fix (`from __future__ import annotations`), rule-based chatbot intent handling, and git baseline.
