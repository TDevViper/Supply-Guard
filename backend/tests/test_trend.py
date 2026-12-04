from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from app.db import get_session, headline_hash, init_db
from app.main import app
from app.services.trend_service import get_changes, get_trend


def _seed_event(title: str, fetched_at: str, risk: str, country: str, category: str = "transport") -> None:
    init_db()
    with get_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO headlines (title, source, url, published_at, fetched_at, hash)
            VALUES (?, 'seed', '', ?, ?, ?)
            """,
            (title, fetched_at[:10], fetched_at, headline_hash(title)),
        )
        conn.execute(
            """
            INSERT INTO classifications (headline_id, risk, category, country, method, model, created_at)
            VALUES (?, ?, ?, ?, 'rules', 'rules', ?)
            """,
            (cur.lastrowid, risk, category, country, fetched_at),
        )


def test_trend_returns_exact_counts_including_zero_days():
    # Seed 3 active days inside a 7-day window ending 2026-12-04 (leaving 4 zero-event days).
    _seed_event("e1", "2026-11-30T10:00:00+00:00", "low", "India")
    _seed_event("e2", "2026-12-03T09:00:00+00:00", "medium", "India")
    _seed_event("e3", "2026-12-03T11:00:00+00:00", "low", "Germany")
    _seed_event("e4", "2026-12-04T08:00:00+00:00", "high", "India")
    _seed_event("e5", "2026-12-04T09:00:00+00:00", "high", "Germany")
    _seed_event("e6", "2026-12-04T10:00:00+00:00", "medium", "Japan")

    res = get_trend(days=7, reference_date=date(2026, 12, 4))
    assert res["days"] == 7
    assert res["active_days"] == 3
    assert res["series"] == [
        {"date": "2026-11-28", "high": 0, "medium": 0, "low": 0, "total": 0},
        {"date": "2026-11-29", "high": 0, "medium": 0, "low": 0, "total": 0},
        {"date": "2026-11-30", "high": 0, "medium": 0, "low": 1, "total": 1},
        {"date": "2026-12-01", "high": 0, "medium": 0, "low": 0, "total": 0},
        {"date": "2026-12-02", "high": 0, "medium": 0, "low": 0, "total": 0},
        {"date": "2026-12-03", "high": 0, "medium": 1, "low": 1, "total": 2},
        {"date": "2026-12-04", "high": 2, "medium": 1, "low": 0, "total": 3},
    ]
    # Regions on 2026-12-03: {India: medium, Germany: low} -> high=0, med=1, low=1
    # Regions on 2026-12-04: {India: high, Germany: high, Japan: medium} -> high=2, med=1, low=0
    assert res["region_deltas"] == {"high": 2, "medium": 0, "low": -1}


def test_change_detection_flags_escalations_and_ignores_unchanged():
    since = "2026-12-04T00:00:00+00:00"
    # Before `since`
    _seed_event("India med before", "2026-12-03T12:00:00+00:00", "medium", "India")
    _seed_event("China low before", "2026-12-03T12:00:00+00:00", "low", "China")
    _seed_event("Japan high before", "2026-12-03T12:00:00+00:00", "high", "Japan")
    _seed_event("Germany idle", "2026-12-03T12:00:00+00:00", "medium", "Germany")

    # At/after `since`
    _seed_event("India flood now", "2026-12-04T06:00:00+00:00", "high", "India", "weather")
    _seed_event("China still low", "2026-12-04T06:00:00+00:00", "low", "China")
    _seed_event("Japan still high", "2026-12-04T06:00:00+00:00", "high", "Japan")

    res = get_changes(since=since)
    assert len(res["region_changes"]) == 1
    change = res["region_changes"][0]
    assert change["country"] == "India"
    assert change["from_risk"] == "medium"
    assert change["to_risk"] == "high"
    assert change["direction"] == "escalated"

    high_titles = {ev["title"] for ev in res["new_high_events"]}
    assert high_titles == {"India flood now", "Japan still high"}


def test_trend_and_changes_api_validation(disable_ollama):
    _seed_event("Seeded event", "2026-12-04T08:00:00+00:00", "high", "India")
    with TestClient(app) as client:
        r_ok = client.get("/api/trend?days=7")
        assert r_ok.status_code == 200
        assert len(r_ok.json()["series"]) == 7

        assert client.get("/api/trend?days=0").status_code == 422
        assert client.get("/api/trend?days=400").status_code == 422

        r_chg = client.get("/api/changes")
        assert r_chg.status_code == 200
        assert "region_changes" in r_chg.json()
        assert "new_high_events" in r_chg.json()

        assert client.get("/api/changes?since=not-a-date").status_code == 422
