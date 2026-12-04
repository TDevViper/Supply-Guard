"""User supply chain entities (suppliers, routes), CSV import, and exposure scoring."""
from __future__ import annotations

import csv
import io
import json
import math
import sqlite3
from pathlib import Path

from app.db import get_session, utc_now_iso
from app.services.geo import COUNTRY_COORDS, canonical_country, coords_for, find_country_in_text
from app.services.risk_engine import RISK_PRIORITY, calculate_risk, get_enriched_news

DEMO_CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "demo_suppliers.csv"

_CHOKEPOINT_RULES: dict[str, tuple[set[str], tuple[str, ...]]] = {
    "suez": ({"Egypt", "Middle East"}, ("suez", "red sea")),
    "suez canal": ({"Egypt", "Middle East"}, ("suez", "red sea")),
    "red sea": ({"Middle East", "Egypt"}, ("red sea", "suez", "hormuz")),
    "panama": ({"Global", "South America"}, ("panama",)),
    "panama canal": ({"Global", "South America"}, ("panama",)),
    "hormuz": ({"Middle East"}, ("hormuz",)),
    "strait of hormuz": ({"Middle East"}, ("hormuz",)),
    "malacca": ({"Singapore", "Indonesia", "Southeast Asia"}, ("malacca",)),
}


class DuplicateSupplierError(ValueError):
    """Raised when a supplier with the same name already exists."""


class NotFoundError(ValueError):
    """Raised when a supplier or route ID does not exist."""


def _validate_spend_share(conn: sqlite3.Connection, spend_share: float, exclude_id: int | None = None) -> float:
    if not math.isfinite(spend_share) or spend_share < 0 or spend_share > 100:
        raise ValueError("spend_share must be between 0 and 100")
    if exclude_id is None:
        row = conn.execute("SELECT COALESCE(SUM(spend_share), 0) AS total FROM suppliers").fetchone()
    else:
        row = conn.execute(
            "SELECT COALESCE(SUM(spend_share), 0) AS total FROM suppliers WHERE id != ?",
            (exclude_id,),
        ).fetchone()
    existing_total = float(row["total"]) if row else 0.0
    if existing_total + spend_share > 100.0 + 1e-6:
        remaining = max(0.0, round(100.0 - existing_total, 2))
        raise ValueError(f"Total spend_share cannot exceed 100% (only {remaining}% remaining)")
    return round(float(spend_share), 2)


def _row_to_supplier(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "country": row["country"],
        "city": row["city"],
        "category": row["category"],
        "spend_share": float(row["spend_share"]),
        "created_at": row["created_at"],
    }


def _row_to_route(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "origin": row["origin"],
        "destination": row["destination"],
        "via_points": json.loads(row["via_points"] or "[]"),
        "created_at": row["created_at"],
    }


def list_suppliers() -> list[dict]:
    with get_session() as conn:
        rows = conn.execute("SELECT * FROM suppliers ORDER BY spend_share DESC, id ASC").fetchall()
    return [_row_to_supplier(r) for r in rows]


def create_supplier(name: str, country: str, city: str, category: str, spend_share: float) -> dict:
    clean_name = (name or "").strip()
    clean_country = canonical_country(country)
    if not clean_name:
        raise ValueError("Supplier name is required")
    if not (country or "").strip() or clean_country == "Global":
        if not (country or "").strip():
            raise ValueError("Supplier country is required")

    now = utc_now_iso()
    with get_session() as conn:
        share = _validate_spend_share(conn, spend_share)
        try:
            cur = conn.execute(
                """
                INSERT INTO suppliers (name, name_lower, country, city, category, spend_share, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name,
                    clean_name.lower(),
                    clean_country,
                    (city or "").strip(),
                    (category or "general").strip() or "general",
                    share,
                    now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateSupplierError(f"Supplier '{clean_name}' already exists") from exc
        row = conn.execute("SELECT * FROM suppliers WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_supplier(row)


def update_supplier(
    supplier_id: int, name: str, country: str, city: str, category: str, spend_share: float
) -> dict:
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Supplier name is required")
    if not (country or "").strip():
        raise ValueError("Supplier country is required")
    clean_country = canonical_country(country)

    with get_session() as conn:
        existing = conn.execute("SELECT id FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
        if not existing:
            raise NotFoundError("Supplier not found")
        share = _validate_spend_share(conn, spend_share, exclude_id=supplier_id)
        try:
            conn.execute(
                """
                UPDATE suppliers
                SET name = ?, name_lower = ?, country = ?, city = ?, category = ?, spend_share = ?
                WHERE id = ?
                """,
                (
                    clean_name,
                    clean_name.lower(),
                    clean_country,
                    (city or "").strip(),
                    (category or "general").strip() or "general",
                    share,
                    supplier_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateSupplierError(f"Supplier '{clean_name}' already exists") from exc
        row = conn.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
    return _row_to_supplier(row)


def delete_supplier(supplier_id: int) -> None:
    with get_session() as conn:
        cur = conn.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))
        if cur.rowcount == 0:
            raise NotFoundError("Supplier not found")


def import_suppliers_csv(csv_text: str) -> dict:
    text = (csv_text or "").strip()
    if not text:
        return {"imported": 0, "skipped": 0, "errors": ["CSV text is empty"], "suppliers": []}

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return {"imported": 0, "skipped": 0, "errors": ["Missing CSV header row"], "suppliers": []}

    normalized_fields = {f.strip().lower() for f in reader.fieldnames if f}
    if not {"name", "country", "spend_share"}.issubset(normalized_fields):
        return {
            "imported": 0,
            "skipped": 0,
            "errors": ["CSV must include columns: name, country, spend_share"],
            "suppliers": [],
        }

    imported: list[dict] = []
    errors: list[str] = []
    skipped = 0

    for row_num, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        name = row.get("name", "")
        country = row.get("country", "")
        city = row.get("city", "")
        category = row.get("category", "general") or "general"
        share_raw = row.get("spend_share", "")

        try:
            share = float(share_raw)
        except (TypeError, ValueError):
            skipped += 1
            errors.append(f"Row {row_num}: invalid spend_share '{share_raw}'")
            continue

        try:
            created = create_supplier(name, country, city, category, share)
            imported.append(created)
        except (ValueError, DuplicateSupplierError) as exc:
            skipped += 1
            errors.append(f"Row {row_num}: {exc}")

    return {"imported": len(imported), "skipped": skipped, "errors": errors, "suppliers": imported}


def list_routes() -> list[dict]:
    with get_session() as conn:
        rows = conn.execute("SELECT * FROM routes ORDER BY id DESC").fetchall()
    return [_row_to_route(r) for r in rows]


def create_route(origin: str, destination: str, via_points: list[str] | None = None, name: str = "") -> dict:
    orig = (origin or "").strip()
    dest = (destination or "").strip()
    if not orig or not dest:
        raise ValueError("Both origin and destination are required")
    vias = [v.strip() for v in (via_points or []) if v and v.strip()]
    route_name = (name or "").strip() or f"{orig} -> {dest}"
    now = utc_now_iso()

    with get_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO routes (name, origin, destination, via_points, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (route_name, orig, dest, json.dumps(vias), now),
        )
        row = conn.execute("SELECT * FROM routes WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row_to_route(row)


def update_route(
    route_id: int, origin: str, destination: str, via_points: list[str] | None = None, name: str = ""
) -> dict:
    orig = (origin or "").strip()
    dest = (destination or "").strip()
    if not orig or not dest:
        raise ValueError("Both origin and destination are required")
    vias = [v.strip() for v in (via_points or []) if v and v.strip()]
    route_name = (name or "").strip() or f"{orig} -> {dest}"

    with get_session() as conn:
        cur = conn.execute(
            """
            UPDATE routes
            SET name = ?, origin = ?, destination = ?, via_points = ?
            WHERE id = ?
            """,
            (route_name, orig, dest, json.dumps(vias), route_id),
        )
        if cur.rowcount == 0:
            raise NotFoundError("Route not found")
        row = conn.execute("SELECT * FROM routes WHERE id = ?", (route_id,)).fetchone()
    return _row_to_route(row)


def delete_route(route_id: int) -> None:
    with get_session() as conn:
        cur = conn.execute("DELETE FROM routes WHERE id = ?", (route_id,))
        if cur.rowcount == 0:
            raise NotFoundError("Route not found")


def _match_point_events(point: str, events: list[dict]) -> list[dict]:
    p = (point or "").strip()
    if not p:
        return []
    key = p.lower()
    countries: set[str] = set()
    keywords: tuple[str, ...] = (key,)

    if key in _CHOKEPOINT_RULES:
        countries, keywords = _CHOKEPOINT_RULES[key]
    else:
        for cp_key, (cp_countries, cp_kws) in _CHOKEPOINT_RULES.items():
            if cp_key in key:
                countries = set(cp_countries)
                keywords = cp_kws
                break
        if not countries:
            detected = find_country_in_text(p)
            if detected != "Global":
                countries = {detected}
            else:
                cand = canonical_country(p)
                if cand in COUNTRY_COORDS and cand != "Global":
                    countries = {cand}

    matched: list[dict] = []
    for ev in events:
        title_l = ev["title"].lower()
        if ev["country"] in countries or any(kw in title_l for kw in keywords):
            matched.append(ev)
    return matched


def _suggest_alternatives(current_country: str, risk_by_country: dict[str, dict], limit: int = 3) -> list[dict]:
    candidates: list[tuple[int, int, int, str, str, int]] = []
    for region in COUNTRY_COORDS:
        if region in ("Global", current_country):
            continue
        info = risk_by_country.get(region)
        if info:
            r_risk = info["risk"]
            r_score = info["score"]
            r_events = info["total_events"]
        else:
            r_risk = "low"
            r_score = 0
            r_events = 0
        candidates.append((RISK_PRIORITY[r_risk], r_score, r_events, region, r_risk, r_score))

    candidates.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    return [
        {"country": region, "risk": r_risk, "score": r_score}
        for _, _, _, region, r_risk, r_score in candidates[:limit]
    ]


def calculate_exposure(limit: int = 100) -> dict:
    """Compute supplier and route risk exposure against live persisted events."""
    events = get_enriched_news(limit=limit)
    risks = calculate_risk(limit=limit)
    risk_by_country = {r["country"]: r for r in risks}

    suppliers_out: list[dict] = []
    high_spend = 0.0
    medium_spend = 0.0
    low_spend = 0.0
    total_spend = 0.0
    flagged_suppliers = 0

    for sup in list_suppliers():
        city_l = sup["city"].lower()
        matched = [
            ev for ev in events
            if ev["country"] == sup["country"] or (city_l and city_l in ev["title"].lower())
        ]
        if matched:
            top = max(matched, key=lambda e: RISK_PRIORITY[e["risk"]])
            sup_risk = top["risk"]
            top_event = top["title"]
        elif sup["country"] in risk_by_country:
            info = risk_by_country[sup["country"]]
            sup_risk = info["risk"]
            top_event = info["event"]
        else:
            sup_risk = "low"
            top_event = None

        share = sup["spend_share"]
        total_spend += share
        if sup_risk == "high":
            high_spend += share
            flagged_suppliers += 1
        elif sup_risk == "medium":
            medium_spend += share
        else:
            low_spend += share

        lat, lng = coords_for(sup["country"])
        alternatives = _suggest_alternatives(sup["country"], risk_by_country) if sup_risk != "low" else []
        suppliers_out.append({
            **sup,
            "risk": sup_risk,
            "lat": lat,
            "lng": lng,
            "matching_events": len(matched),
            "top_event": top_event,
            "alternatives": alternatives,
        })

    routes_out: list[dict] = []
    flagged_routes = 0
    for route in list_routes():
        all_matched: dict[int, dict] = {}
        flagged_via: list[str] = []

        for pt in [route["origin"], route["destination"]]:
            for ev in _match_point_events(pt, events):
                all_matched[ev["id"]] = ev

        for via in route["via_points"]:
            via_events = _match_point_events(via, events)
            for ev in via_events:
                all_matched[ev["id"]] = ev
            if any(ev["risk"] in ("high", "medium") for ev in via_events):
                flagged_via.append(via)

        matched_list = list(all_matched.values())
        if matched_list:
            top = max(matched_list, key=lambda e: RISK_PRIORITY[e["risk"]])
            route_risk = top["risk"]
            top_event = top["title"]
        else:
            route_risk = "low"
            top_event = None

        if route_risk == "high" or flagged_via:
            flagged_routes += 1

        routes_out.append({
            **route,
            "risk": route_risk,
            "flagged_via": flagged_via,
            "matching_events": len(matched_list),
            "top_event": top_event,
        })

    return {
        "exposure_score": round(high_spend, 2),
        "total_spend_share": round(total_spend, 2),
        "high_spend": round(high_spend, 2),
        "medium_spend": round(medium_spend, 2),
        "low_spend": round(low_spend, 2),
        "flagged_suppliers": flagged_suppliers,
        "flagged_routes": flagged_routes,
        "suppliers": suppliers_out,
        "routes": routes_out,
    }


def load_demo_suppliers() -> dict:
    return import_suppliers_csv(DEMO_CSV_PATH.read_text(encoding="utf-8"))
