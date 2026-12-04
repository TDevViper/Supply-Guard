"""Historical 7-day trend aggregation and risk change detection."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from app.db import get_session
from app.services.risk_engine import RISK_PRIORITY


def _parse_iso_utc(raw: str) -> datetime:
    s = raw.strip()
    if not s:
        raise ValueError("Timestamp cannot be empty")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        dt = datetime.fromisoformat(s + "T00:00:00+00:00")
    else:
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_since(since: str | None) -> datetime:
    if since is None or not since.strip():
        return datetime.now(timezone.utc) - timedelta(hours=24)
    try:
        return _parse_iso_utc(since)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO timestamp for 'since': {since}") from exc


def _region_risk_counts_for_day(rows: list[dict], target_day: str) -> dict[str, int]:
    by_country: dict[str, str] = {}
    for r in rows:
        if r["day"] != target_day:
            continue
        c = r["country"]
        prev = by_country.get(c)
        if prev is None or RISK_PRIORITY[r["risk"]] > RISK_PRIORITY[prev]:
            by_country[c] = r["risk"]
    counts = {"high": 0, "medium": 0, "low": 0}
    for risk in by_country.values():
        counts[risk] += 1
    return counts


def get_trend(days: int = 7, reference_date: date | None = None) -> dict:
    """Return daily high/medium/low event counts over the last `days` calendar days."""
    end_day = reference_date or datetime.now(timezone.utc).date()
    start_day = end_day - timedelta(days=days - 1)
    start_str, end_str = start_day.isoformat(), end_day.isoformat()

    buckets: dict[str, dict[str, int]] = {
        (start_day + timedelta(days=i)).isoformat(): {"high": 0, "medium": 0, "low": 0, "total": 0}
        for i in range(days)
    }

    with get_session() as conn:
        rows = conn.execute(
            """
            SELECT substr(h.fetched_at, 1, 10) AS day, c.risk, c.country
            FROM headlines h
            JOIN classifications c ON c.headline_id = h.id
            WHERE substr(h.fetched_at, 1, 10) >= ? AND substr(h.fetched_at, 1, 10) <= ?
              AND h.id IN (SELECT MIN(id) FROM headlines GROUP BY COALESCE(cluster_id, id))
            """,
            (start_str, end_str),
        ).fetchall()

    dict_rows = [dict(r) for r in rows]
    for r in dict_rows:
        bucket = buckets.get(r["day"])
        if bucket and r["risk"] in ("high", "medium", "low"):
            bucket[r["risk"]] += 1
            bucket["total"] += 1

    series = [{"date": day, **buckets[day]} for day in sorted(buckets)]
    active_days = sum(1 for pt in series if pt["total"] > 0)

    region_deltas = None
    if active_days >= 2 and len(series) >= 2:
        today_counts = _region_risk_counts_for_day(dict_rows, series[-1]["date"])
        yesterday_counts = _region_risk_counts_for_day(dict_rows, series[-2]["date"])
        region_deltas = {
            k: today_counts[k] - yesterday_counts[k] for k in ("high", "medium", "low")
        }

    return {
        "days": days,
        "active_days": active_days,
        "series": series,
        "region_deltas": region_deltas,
    }


def get_changes(since: str | None = None) -> dict:
    """Detect region risk transitions and new high-risk events since `since`."""
    since_dt = parse_since(since)
    since_iso = since_dt.isoformat(timespec="seconds")

    with get_session() as conn:
        rows = conn.execute(
            """
            SELECT h.id, h.title, h.fetched_at, c.country, c.risk, c.category
            FROM headlines h
            JOIN classifications c ON c.headline_id = h.id
            ORDER BY h.fetched_at ASC, h.id ASC
            """
        ).fetchall()

    before_by_country: dict[str, list[dict]] = defaultdict(list)
    after_by_country: dict[str, list[dict]] = defaultdict(list)
    new_high_events: list[dict] = []

    for row in rows:
        item = dict(row)
        try:
            fetched_dt = _parse_iso_utc(item["fetched_at"])
        except ValueError:
            continue
        if fetched_dt < since_dt:
            before_by_country[item["country"]].append(item)
        else:
            after_by_country[item["country"]].append(item)
            if item["risk"] == "high":
                new_high_events.append({
                    "id": item["id"],
                    "title": item["title"],
                    "country": item["country"],
                    "category": item["category"],
                    "fetched_at": item["fetched_at"],
                })

    region_changes: list[dict] = []
    for country, after_events in after_by_country.items():
        before_events = before_by_country.get(country)
        if not before_events:
            continue
        prev_top = max(before_events, key=lambda e: RISK_PRIORITY[e["risk"]])
        curr_top = max(after_events, key=lambda e: RISK_PRIORITY[e["risk"]])
        if prev_top["risk"] != curr_top["risk"]:
            escalated = RISK_PRIORITY[curr_top["risk"]] > RISK_PRIORITY[prev_top["risk"]]
            region_changes.append({
                "country": country,
                "from_risk": prev_top["risk"],
                "to_risk": curr_top["risk"],
                "direction": "escalated" if escalated else "improved",
                "event": curr_top["title"],
                "category": curr_top["category"],
            })

    region_changes.sort(
        key=lambda c: (c["direction"] == "escalated", RISK_PRIORITY[c["to_risk"]]),
        reverse=True,
    )
    new_high_events.reverse()

    return {
        "since": since_iso,
        "region_changes": region_changes,
        "new_high_events": new_high_events[:20],
    }
