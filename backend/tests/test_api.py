from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_root_and_status(disable_ollama):
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "SupplyGuard API" in root.json()["message"]

        st = client.get("/api/status")
        assert st.status_code == 200
        body = st.json()
        assert body["news_source"] in ("sample", "newsapi", "rss")
        assert isinstance(body["sources"], list)
        assert set(body["ai"].keys()) == {"model", "url", "available"}


def test_news_schema_and_limit_validation(disable_ollama):
    with TestClient(app) as client:
        res = client.get("/api/news?limit=10")
        assert res.status_code == 200
        items = res.json()
        assert len(items) == 10
        for item in items:
            assert set(item.keys()) == {
                "id", "title", "country", "risk", "category", "time", "source", "url",
                "method", "explanation", "cluster_id", "source_count",
            }
            assert isinstance(item["explanation"], str) and len(item["explanation"]) > 0
            assert item["source_count"] >= 1
            assert item["risk"] in ("high", "medium", "low")
            assert item["category"] in ("weather", "war", "transport", "politics")
            assert item["method"] in ("rules", "ollama")

        assert client.get("/api/news?limit=0").status_code == 422
        assert client.get("/api/news?limit=-1").status_code == 422


def test_sse_stream_endpoint(disable_ollama):
    with TestClient(app) as client:
        res = client.get("/api/stream?once=1")
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/event-stream")
        assert "event: connected" in res.text


def test_risk_schema_and_limit_validation(disable_ollama):
    with TestClient(app) as client:
        res = client.get("/api/risk?limit=20")
        assert res.status_code == 200
        items = res.json()
        assert len(items) > 0
        for item in items:
            assert set(item.keys()) == {
                "country", "risk", "category", "event", "lat", "lng", "total_events", "counts", "score"
            }
            assert 0 <= item["score"] <= 100
            counts = item["counts"]
            assert counts["high"] + counts["medium"] + counts["low"] == item["total_events"]

        assert client.get("/api/risk?limit=0").status_code == 422
        assert client.get("/api/risk?limit=-1").status_code == 422


def test_chat_endpoint_intents(disable_ollama):
    with TestClient(app) as client:
        for message in ("hi", "whats up ?", "What is happening in India?", "Summarize transport risks"):
            res = client.post("/api/chat", json={"message": message, "history": []})
            assert res.status_code == 200
            body = res.json()
            assert isinstance(body["reply"], str) and len(body["reply"]) > 0
            assert body["method"] == "rules"
