from __future__ import annotations

import json
import time

from app.services import nlp_service


def test_ollama_clean_json(fake_ollama):
    state, _ = fake_ollama
    state["response_text"] = json.dumps({
        "risk": "high",
        "category": "weather",
        "country": "China",
        "reason": "Severe river flooding disrupts Chinese port cargo.",
    })

    res = nlp_service.classify_headline("Flooding hits Shanghai port")
    assert res == {
        "risk": "high",
        "category": "weather",
        "country": "China",
        "method": "ollama",
        "explanation": "Severe river flooding disrupts Chinese port cargo.",
    }


def test_ollama_normalises_casing_and_aliases(fake_ollama):
    state, _ = fake_ollama
    state["response_text"] = json.dumps({"risk": "High", "category": "TRANSPORT", "country": "PRC"})

    res = nlp_service.classify_headline("Terminal congestion reported")
    assert res["risk"] == "high"
    assert res["category"] == "transport"
    assert res["country"] == "China"
    assert res["method"] == "ollama"


def test_ollama_invalid_values_fallback_per_field(fake_ollama):
    state, _ = fake_ollama
    state["response_text"] = json.dumps({
        "risk": "catastrophic",
        "category": "alien_invasion",
        "country": "USA",
    })

    res = nlp_service.classify_headline("Hurricane threatens shipping lanes")
    assert res["risk"] == "high"        # from rules fallback
    assert res["category"] == "weather" # from rules fallback
    assert res["country"] == "United States"  # valid alias kept from Ollama
    assert res["method"] == "ollama"


def test_ollama_non_json_falls_back_to_rules(fake_ollama):
    state, _ = fake_ollama
    state["response_text"] = "Sorry, I cannot classify headlines right now."

    res = nlp_service.classify_headline("Dock workers strike in Rotterdam")
    assert res["method"] == "rules"
    assert res["risk"] == "high"
    assert res["category"] == "transport"
    assert res["country"] == "Netherlands"


def test_ollama_connection_refused_trips_circuit_breaker():
    start = time.monotonic()
    first = nlp_service.classify_headline("Flood disrupts China port")
    elapsed_first = time.monotonic() - start

    assert first["method"] == "rules"
    assert not nlp_service.ollama_status()["available"]
    assert elapsed_first < 2.0

    # Subsequent calls must skip network completely while circuit breaker is open.
    start2 = time.monotonic()
    second = nlp_service.classify_headline("Earthquake hits Japan factories")
    elapsed_second = time.monotonic() - start2

    assert second["method"] == "rules"
    assert elapsed_second < 0.05
