from __future__ import annotations

import pytest

from app.services import nlp_service

HEADLINE_CASES = [
    # Weather
    ("Major flood disrupts Yangtze River ports in China", "high", "weather", "China"),
    ("Severe typhoon threatens manufacturing hubs in Taiwan", "high", "weather", "Taiwan"),
    ("Earthquake halts semiconductor factories in Japan", "high", "weather", "Japan"),
    ("Wildfire threatens regional logistics in Australia", "high", "weather", "Australia"),
    ("Drought eases along Panama Canal shipping lanes", "medium", "weather", "Global"),
    # War / Conflict / Cyber
    ("Military blockade disrupts shipping in Red Sea", "high", "war", "Middle East"),
    ("Cyber attack halts container terminal operations in Germany", "high", "war", "Germany"),
    ("Military conflict eases after ceasefire talks in Ukraine", "medium", "war", "Ukraine"),
    ("Airstrike damages rail infrastructure near Odesa", "high", "war", "Ukraine"),
    # Transport
    ("Dock workers strike threatens port operations in Rotterdam", "high", "transport", "Netherlands"),
    ("Port congestion eases after new shift agreement in Los Angeles", "low", "transport", "United States"),
    ("Container shipping delays hit Singapore terminals", "medium", "transport", "Singapore"),
    ("Rail freight disruption delays auto exports in Mexico", "medium", "transport", "Mexico"),
    ("Shipping operations recover at Busan terminal", "low", "transport", "South Korea"),
    # Politics
    ("New tariff policy threatens electronics trade in Vietnam", "medium", "politics", "Vietnam"),
    ("Trade agreement boosts bilateral commerce in India", "low", "politics", "India"),
    ("Export ban disrupts raw material shipments from Indonesia", "medium", "politics", "Indonesia"),
    ("Trade talks improve customs clearance in France", "low", "politics", "France"),
    # Tricky edge cases
    ("Quarterly earnings report shows steady growth in Germany", "low", "transport", "Germany"),
    ("Annual financial report notes stable demand in Brazil", "low", "transport", "Brazil"),
]


@pytest.mark.parametrize("headline,expected_risk,expected_category,expected_country", HEADLINE_CASES)
def test_rule_classification(disable_ollama, headline, expected_risk, expected_category, expected_country):
    result = nlp_service.classify_headline(headline)
    assert result["method"] == "rules"
    assert result["risk"] == expected_risk
    assert result["category"] == expected_category
    assert result["country"] == expected_country


def test_report_does_not_match_port(disable_ollama):
    """Substring 'port' inside 'report' must not trigger high/medium transport risk."""
    res = nlp_service._fallback("Quarterly earnings report shows steady growth in Germany")
    assert res["risk"] == "low"
    assert res["country"] == "Germany"


def test_eases_lowers_risk_on_congestion(disable_ollama):
    disrupted = nlp_service._fallback("Port congestion disrupts freight in China")
    eased = nlp_service._fallback("Port congestion eases in China")
    assert disrupted["risk"] == "medium"
    assert eased["risk"] == "low"
