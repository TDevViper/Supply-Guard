from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_db_path, get_session, headline_hash, init_db
from app.main import app
from app.services import ingestion_service, nlp_service, risk_engine


def test_schema_version_migration_is_idempotent():
    db_path = init_db()
    init_db(db_path)

    with get_session(db_path) as conn:
        versions = [r["version"] for r in conn.execute("SELECT version FROM schema_version ORDER BY version").fetchall()]
        assert versions == [1, 2, 3, 4, 5]


def test_duplicate_headline_produces_one_row(disable_ollama):
    init_db()
    batch = [
        {"title": "Flood disrupts Yangtze ports in China", "source": "test", "time": "2026-12-04"},
        {"title": "  flood disrupts yangtze ports in china  ", "source": "test2", "time": "2026-12-04"},
    ]
    inserted = ingestion_service.run_fetch_cycle(headlines=batch)
    assert inserted == 1
    assert ingestion_service.count_headlines() == 1

    # Direct SQL insert with the same hash must violate UNIQUE constraint.
    with pytest.raises(sqlite3.IntegrityError):
        with get_session() as conn:
            conn.execute(
                "INSERT INTO headlines (title, fetched_at, hash) VALUES (?, ?, ?)",
                ("Dup", "2026-12-04T00:00:00+00:00", headline_hash(batch[0]["title"])),
            )


def test_classification_stores_method_and_model(fake_ollama):
    state, _ = fake_ollama
    state["response_text"] = json.dumps({"risk": "high", "category": "weather", "country": "China"})

    inserted = ingestion_service.run_fetch_cycle(
        headlines=[{"title": "Flood disrupts Shanghai port", "source": "reuters", "url": "https://example.com/1"}]
    )
    assert inserted == 1

    with get_session() as conn:
        row = conn.execute(
            """
            SELECT h.title, h.url, c.risk, c.category, c.country, c.method, c.model
            FROM headlines h
            JOIN classifications c ON c.headline_id = h.id
            """
        ).fetchone()
        assert dict(row) == {
            "title": "Flood disrupts Shanghai port",
            "url": "https://example.com/1",
            "risk": "high",
            "category": "weather",
            "country": "China",
            "method": "ollama",
            "model": nlp_service.OLLAMA_MODEL,
        }


def test_running_fetch_twice_keeps_row_count_and_skips_reclassification(disable_ollama, monkeypatch):
    calls = 0
    orig = nlp_service.classify_many

    def tracked(headlines):
        nonlocal calls
        calls += 1
        return orig(headlines)

    monkeypatch.setattr(nlp_service, "classify_many", tracked)

    first = ingestion_service.run_fetch_cycle(limit=15)
    second = ingestion_service.run_fetch_cycle(limit=15)

    assert first == 15
    assert second == 0
    assert calls == 1
    assert ingestion_service.count_headlines() == 15


def test_restart_serves_persisted_data_without_calling_ollama(fake_ollama, monkeypatch):
    state, _ = fake_ollama
    state["response_text"] = json.dumps({"risk": "high", "category": "transport", "country": "Germany"})

    ingestion_service.run_fetch_cycle(
        headlines=[{"title": "Dock strike hits Hamburg terminal", "source": "feed", "time": "2026-12-04"}]
    )
    assert len(state["requests"]) == 1

    # Simulate fresh process restart: clear in-memory caches and reset request log.
    with nlp_service._cache_lock:
        nlp_service._cache.clear()
    state["requests"].clear()
    monkeypatch.setattr(
        risk_engine, "run_fetch_cycle", lambda *a, **kw: pytest.fail("Should not re-fetch when DB has data")
    )

    db_file = str(get_db_path())
    backend_dir = str(Path(__file__).resolve().parents[1])
    code = (
        "import time\n"
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "with TestClient(app) as c:\n"
        "    t0 = time.monotonic()\n"
        "    r = c.get('/api/news?limit=10')\n"
        "    dt = time.monotonic() - t0\n"
        "    assert r.status_code == 200\n"
        "    data = r.json()\n"
        "    assert len(data) == 1\n"
        "    assert data[0]['title'] == 'Dock strike hits Hamburg terminal'\n"
        "    assert data[0]['method'] == 'ollama'\n"
        "    assert dt < 1.0\n"
    )
    env = {
        **os.environ,
        "DATABASE_PATH": db_file,
        "OLLAMA_BASE_URL": fake_ollama[1],
    }
    proc = subprocess.run([sys.executable, "-c", code], cwd=backend_dir, env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert state["requests"] == []


def test_delete_db_file_recovers_automatically(disable_ollama):
    with TestClient(app) as client:
        r1 = client.get("/api/news?limit=5")
        assert r1.status_code == 200
        assert len(r1.json()) == 5

        db_path = get_db_path()
        assert db_path.exists()
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(db_path) + suffix)
            if p.exists():
                p.unlink()

        start = time.monotonic()
        r2 = client.get("/api/news?limit=5")
        assert r2.status_code == 200
        assert len(r2.json()) == 5
        assert db_path.exists()
        assert time.monotonic() - start < 5.0
