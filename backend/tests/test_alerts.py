from __future__ import annotations

import json
import socket
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.db import get_session, headline_hash, init_db
from app.main import app
from app.services import alert_service, ingestion_service
from app.services import supply_chain_service as sc


def _seed_headline(title: str, fetched_at: str, risk: str, country: str, category: str = "weather", cluster_id: int | None = None) -> int:
    init_db()
    with get_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO headlines (title, source, url, published_at, fetched_at, hash, cluster_id)
            VALUES (?, 'seed', '', ?, ?, ?, ?)
            """,
            (title, fetched_at[:10], fetched_at, headline_hash(title), cluster_id),
        )
        rid = cur.lastrowid
        if cluster_id is None:
            conn.execute("UPDATE headlines SET cluster_id = ? WHERE id = ?", (rid, rid))
        conn.execute(
            """
            INSERT INTO classifications (headline_id, risk, category, country, method, model, explanation, created_at)
            VALUES (?, ?, ?, ?, 'rules', 'rules', 'Seeded', ?)
            """,
            (rid, risk, category, country, fetched_at),
        )
    return rid


@pytest.fixture
def fake_webhook(monkeypatch):
    received: list[dict] = []
    state = {"status": 200}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            received.append(json.loads(raw))
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("ALERT_WEBHOOK_URL", f"http://127.0.0.1:{port}/secret-hook-token")
    try:
        yield received, state
    finally:
        server.shutdown()
        server.server_close()


def test_rule_fires_only_on_matching_new_event():
    init_db()
    # Old event from 3 days ago (must NOT trigger)
    _seed_headline("Old flood in China", "2026-12-01T10:00:00+00:00", "high", "China", "weather")

    rule = alert_service.create_rule(
        name="China Weather Watch",
        region="China",
        min_risk="high",
        category="weather",
        channel="in_app",
        created_at="2026-12-04T08:00:00+00:00",
    )

    # New non-matching event (Germany) + new matching event (China)
    _seed_headline("Storm hits Germany", "2026-12-04T09:00:00+00:00", "high", "Germany", "weather")
    _seed_headline("New flood hits Yangtze in China", "2026-12-04T09:30:00+00:00", "high", "China", "weather")

    res = alert_service.evaluate_alerts(
        since="2026-12-01T00:00:00+00:00",
        now=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc),
    )
    assert res["triggered"] == 1
    history = alert_service.list_history()
    assert len(history) == 1
    assert history[0]["rule_id"] == rule["id"]
    assert history[0]["title"] == "New flood hits Yangtze in China"


def test_cooldown_suppresses_second_alert_inside_window():
    init_db()
    t0 = datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc)
    alert_service.create_rule(
        name="Global High Watch",
        min_risk="high",
        cooldown_minutes=60,
        created_at=t0.isoformat(timespec="seconds"),
    )

    _seed_headline("First crisis in China", "2026-12-04T08:05:00+00:00", "high", "China")
    res1 = alert_service.evaluate_alerts(since="2026-12-04T08:00:00+00:00", now=t0 + timedelta(minutes=10))
    assert res1["triggered"] == 1

    # Second distinct event 20 minutes later -> suppressed by 60m cooldown
    _seed_headline("Second crisis in Japan", "2026-12-04T08:25:00+00:00", "high", "Japan")
    res2 = alert_service.evaluate_alerts(since="2026-12-04T08:00:00+00:00", now=t0 + timedelta(minutes=30))
    assert res2["triggered"] == 0
    assert res2["suppressed_cooldown"] == 1

    # After 60m cooldown expires -> second event fires
    res3 = alert_service.evaluate_alerts(since="2026-12-04T08:00:00+00:00", now=t0 + timedelta(minutes=75))
    assert res3["triggered"] == 1
    assert len(alert_service.list_history()) == 2


def test_fake_webhook_receives_exactly_one_post_per_qualifying_event(fake_webhook):
    received, _ = fake_webhook
    init_db()
    t0 = datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc)
    alert_service.create_rule(
        name="Taiwan Webhook",
        region="Taiwan",
        min_risk="high",
        channel="webhook",
        cooldown_minutes=0,
        created_at=t0.isoformat(timespec="seconds"),
    )

    cid = _seed_headline("Typhoon shuts factories in Taiwan", "2026-12-04T08:10:00+00:00", "high", "Taiwan")
    # Second source reporting the same cluster
    _seed_headline("Taiwan factories shut by typhoon", "2026-12-04T08:15:00+00:00", "high", "Taiwan", cluster_id=cid)

    alert_service.evaluate_alerts(since="2026-12-04T08:00:00+00:00", now=t0 + timedelta(minutes=20))
    alert_service.evaluate_alerts(since="2026-12-04T08:00:00+00:00", now=t0 + timedelta(minutes=25))

    assert len(received) == 1
    assert received[0]["country"] == "Taiwan"


def test_webhook_failure_is_retried_sanitized_and_does_not_break_ingestion(disable_ollama, monkeypatch):
    # Closed local port -> connection refused
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        closed_port = s.getsockname()[1]

    secret_token = "super-secret-slack-token-xyz"
    monkeypatch.setenv("ALERT_WEBHOOK_URL", f"http://127.0.0.1:{closed_port}/{secret_token}")

    alert_service.create_rule(
        name="Down Webhook Rule",
        region="China",
        min_risk="high",
        channel="webhook",
        created_at="2020-01-01T00:00:00+00:00",
    )

    inserted = ingestion_service.run_fetch_cycle(
        headlines=[{"title": "Major flood disrupts Yangtze ports in China", "source": "test"}]
    )
    assert inserted == 1

    history = alert_service.list_history()
    assert len(history) == 1
    assert history[0]["status"] == "failed"
    assert history[0]["attempts"] == 2
    assert secret_token not in history[0]["error"]


def test_simulated_day_produces_no_duplicate_alerts_and_supports_digest(disable_ollama):
    init_db()
    sup = sc.create_supplier("TSMC Fab", "Taiwan", "Hsinchu", "semiconductors", 25)
    t0 = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)

    alert_service.create_rule(
        name="Supplier Watch",
        supplier_id=sup["id"],
        min_risk="high",
        channel="in_app",
        cooldown_minutes=0,
        created_at=t0.isoformat(timespec="seconds"),
    )
    alert_service.create_rule(
        name="Daily Digest",
        min_risk="medium",
        channel="in_app",
        digest_mode=True,
        created_at=t0.isoformat(timespec="seconds"),
    )

    # Simulate 4 ingestion cycles over 24 hours with repeated/clustered headlines.
    cid1 = _seed_headline("Typhoon threatens fabs in Taiwan", "2026-12-04T02:00:00+00:00", "high", "Taiwan")
    _seed_headline("Taiwan fabs threatened by typhoon", "2026-12-04T06:00:00+00:00", "high", "Taiwan", cluster_id=cid1)
    _seed_headline("Port congestion in Singapore", "2026-12-04T12:00:00+00:00", "medium", "Singapore", "transport")

    for hour in (3, 7, 13, 18):
        alert_service.evaluate_alerts(since=t0.isoformat(timespec="seconds"), now=t0 + timedelta(hours=hour))

    history = alert_service.list_history()
    # Supplier Watch fires ONCE for Taiwan cluster; Daily Digest queues 2 distinct events (Taiwan + Singapore).
    keys = [(h["rule_id"], h["event_key"]) for h in history]
    assert len(keys) == len(set(keys))
    assert len(history) == 3

    flushed = alert_service.flush_digest()
    assert flushed == 2


def test_alerts_api_crud_and_evaluate(disable_ollama):
    with TestClient(app) as client:
        r = client.post(
            "/api/alerts/rules",
            json={"name": "India High Watch", "region": "India", "min_risk": "high", "channel": "in_app"},
        )
        assert r.status_code == 201
        rid = r.json()["id"]

        assert len(client.get("/api/alerts/rules").json()) == 1
        assert client.patch(f"/api/alerts/rules/{rid}", json={"enabled": False}).json()["enabled"] is False
        assert client.post("/api/alerts/evaluate").status_code == 200
        assert isinstance(client.get("/api/alerts/history").json(), list)
        assert client.delete(f"/api/alerts/rules/{rid}").status_code == 204
