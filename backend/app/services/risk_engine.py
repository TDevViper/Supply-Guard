from __future__ import annotations

from collections import defaultdict

from app.db import get_session
from app.services import nlp_service
from app.services.geo import coords_for
from app.services.ingestion_service import run_fetch_cycle

RISK_PRIORITY = {"low": 1, "medium": 2, "high": 3}
DEFAULT_LIMIT = 30

_SELECT_NEWS_SQL = """
SELECT h.id, h.title, c.country, c.risk, c.category,
       h.published_at AS time, h.source, h.url, c.method,
       c.explanation,
       COALESCE(h.cluster_id, h.id) AS cluster_id,
       counts.source_count AS source_count
FROM headlines h
JOIN classifications c ON c.headline_id = h.id
JOIN (
    SELECT COALESCE(cluster_id, id) AS cid,
           MIN(id) AS rep_id,
           COUNT(*) AS source_count
    FROM headlines
    GROUP BY COALESCE(cluster_id, id)
) counts ON h.id = counts.rep_id
ORDER BY h.fetched_at DESC, h.id ASC
LIMIT ?
"""


def get_enriched_news(limit: int = DEFAULT_LIMIT) -> list[dict]:
    """Read classified headlines from SQLite (populating once if the DB is empty)."""
    with get_session() as conn:
        rows = conn.execute(_SELECT_NEWS_SQL, (limit,)).fetchall()

    if not rows:
        run_fetch_cycle()
        with get_session() as conn:
            rows = conn.execute(_SELECT_NEWS_SQL, (limit,)).fetchall()

    items = []
    for r in rows:
        d = dict(r)
        if not d.get("explanation"):
            d["explanation"] = nlp_service._fallback(d["title"])["explanation"]
        items.append(d)
    return items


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
