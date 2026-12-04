from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services import nlp_service
from scripts.evaluate import evaluate_ollama_model, evaluate_rules, load_dataset
from scripts.evaluate import main as eval_main


def test_rules_accuracy_above_ci_thresholds():
    """CI regression gate against the 120-headline labelled dataset."""
    rows = load_dataset()
    assert len(rows) >= 100

    metrics = evaluate_rules(rows)
    assert metrics["risk_acc"] >= 0.90
    assert metrics["category_acc"] >= 0.92
    assert metrics["country_acc"] >= 0.95
    assert metrics["joint_acc"] >= 0.85


def test_every_classification_returns_non_empty_explanation(fake_ollama):
    rows = load_dataset()
    for r in rows:
        res = nlp_service._fallback(r["title"])
        assert isinstance(res["explanation"], str) and len(res["explanation"].strip()) > 0

    # Ollama response without "reason" still falls back to a non-empty explanation.
    state, _ = fake_ollama
    state["response_text"] = json.dumps({"risk": "medium", "category": "politics", "country": "India"})
    res = nlp_service.classify_headline("New tariff talks begin in India")
    assert res["method"] == "ollama"
    assert len(res["explanation"].strip()) > 0


def test_evaluate_script_runs_end_to_end_and_writes_report(tmp_path, fake_ollama, monkeypatch):
    state, base_url = fake_ollama
    state["response_text"] = json.dumps({
        "risk": "high", "category": "weather", "country": "China", "reason": "Flood risk."
    })
    subset = load_dataset()[:5]
    m = evaluate_ollama_model(subset, model="phi3:mini", base_url=base_url)
    assert m is not None and m["total"] == 5

    out_report = tmp_path / "eval-test.md"
    monkeypatch.setattr(sys, "argv", ["evaluate.py", "--models", "phi3:mini", "--output", str(out_report)])
    assert eval_main() == 0
    content = out_report.read_text(encoding="utf-8")
    assert "Classifier Evaluation Report" in content
    assert "| `rules` |" in content


def test_feedback_endpoint_stores_and_validates(disable_ollama):
    with TestClient(app) as client:
        news = client.get("/api/news?limit=5").json()
        target = news[0]

        # Empty payload rejected
        assert client.post("/api/feedback", json={"headline_id": target["id"]}).status_code == 422
        # Invalid risk rejected
        assert client.post(
            "/api/feedback", json={"headline_id": target["id"], "corrected_risk": "extreme"}
        ).status_code == 422
        # Missing headline rejected
        assert client.post(
            "/api/feedback", json={"headline_id": 999999, "corrected_risk": "high"}
        ).status_code == 404

        res = client.post(
            "/api/feedback",
            json={
                "headline_id": target["id"],
                "corrected_risk": "low",
                "corrected_category": "politics",
                "note": "Actually positive trade agreement",
            },
        )
        assert res.status_code == 201
        body = res.json()
        assert body["headline_id"] == target["id"]
        assert body["corrected_risk"] == "low"
        assert body["corrected_category"] == "politics"

        listed = client.get("/api/feedback").json()
        assert len(listed) >= 1
        assert listed[0]["id"] == body["id"]


def test_checked_in_eval_report_exists():
    reports = list((Path(__file__).resolve().parents[1] / "reports").glob("eval-*.md"))
    assert len(reports) >= 1
