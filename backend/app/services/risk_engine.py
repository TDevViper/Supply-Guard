from collections import defaultdict

from app.services.geo import coords_for
from app.services.news_service import fetch_headlines
from app.services.nlp_service import classify_many

RISK_PRIORITY = {"low": 1, "medium": 2, "high": 3}
DEFAULT_LIMIT = 30


def get_enriched_news(limit: int = DEFAULT_LIMIT) -> list[dict]:
    """Headlines + AI classification. One pass shared by /news and /risk
    (classification itself is cached per headline)."""
    headlines = [h for h in fetch_headlines()[:limit] if h.get("title", "").strip()]
    classified = classify_many([h["title"] for h in headlines])
    return [
        {
            "id":       i + 1,
            "title":    h["title"],
            "country":  c["country"],
            "risk":     c["risk"],
            "category": c["category"],
            "time":     h.get("time", "recent"),
            "source":   h.get("source", ""),
            "method":   c["method"],
        }
        for i, (h, c) in enumerate(zip(headlines, classified))
    ]


def calculate_risk(limit: int = DEFAULT_LIMIT) -> list[dict]:
    """Highest-risk event per country, plus counts and a 0-100 pressure score."""
    by_country: dict[str, list[dict]] = defaultdict(list)
    for item in get_enriched_news(limit):
        by_country[item["country"]].append(item)

    results = []
    for country, events in by_country.items():
        top = max(events, key=lambda e: RISK_PRIORITY[e["risk"]])
        counts = {r: sum(1 for e in events if e["risk"] == r) for r in RISK_PRIORITY}
        score = round(100 * sum(RISK_PRIORITY[e["risk"]] for e in events) / (3 * len(events)))
        lat, lng = coords_for(country)
        results.append({
            "country": country, "risk": top["risk"], "category": top["category"],
            "event": top["title"], "lat": lat, "lng": lng,
            "total_events": len(events), "counts": counts, "score": score,
        })

    results.sort(key=lambda r: (RISK_PRIORITY[r["risk"]], r["counts"]["high"], r["score"]), reverse=True)
    return results
