from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import get_session, headline_hash, init_db
from app.main import app
from app.services import supply_chain_service as sc


def _seed_news(title: str, risk: str, country: str, category: str = "transport") -> None:
    init_db()
    with get_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO headlines (title, source, url, published_at, fetched_at, hash)
            VALUES (?, 'seed', '', '2026-12-04', '2026-12-04T10:00:00+00:00', ?)
            """,
            (title, headline_hash(title)),
        )
        conn.execute(
            """
            INSERT INTO classifications (headline_id, risk, category, country, method, model, explanation, created_at)
            VALUES (?, ?, ?, ?, 'rules', 'rules', 'Seeded for test', '2026-12-04T10:00:00+00:00')
            """,
            (cur.lastrowid, risk, category, country),
        )


def test_exposure_score_and_immediate_delete_update(disable_ollama):
    _seed_news("Flood halts Yangtze port in China", "high", "China", "weather")
    _seed_news("Port congestion slows Mumbai cranes in India", "medium", "India", "transport")
    _seed_news("Trade talks improve customs in France", "low", "France", "politics")

    s_cn = sc.create_supplier("Shenzhen Chip Co", "China", "Shenzhen", "semiconductors", 40)
    sc.create_supplier("Mumbai Pharma", "India", "Mumbai", "chemicals", 30)
    sc.create_supplier("Lyon Alloys", "France", "Lyon", "materials", 30)

    exp = sc.calculate_exposure(limit=50)
    assert exp["exposure_score"] == 40.0
    assert exp["total_spend_share"] == 100.0
    assert exp["high_spend"] == 40.0
    assert exp["medium_spend"] == 30.0
    assert exp["low_spend"] == 30.0
    assert exp["flagged_suppliers"] == 1

    cn_row = next(s for s in exp["suppliers"] if s["id"] == s_cn["id"])
    assert cn_row["risk"] == "high"
    assert len(cn_row["alternatives"]) == 3
    assert all(alt["country"] != "China" for alt in cn_row["alternatives"])
    assert cn_row["alternatives"][0]["risk"] == "low"

    # Deleting the high-risk supplier immediately updates exposure_score.
    sc.delete_supplier(s_cn["id"])
    exp_after = sc.calculate_exposure(limit=50)
    assert exp_after["exposure_score"] == 0.0
    assert exp_after["total_spend_share"] == 60.0


def test_spend_share_validation_and_duplicate_handling(disable_ollama):
    _seed_news("Steady shipping in Japan", "low", "Japan")
    with TestClient(app) as client:
        assert client.post(
            "/api/suppliers",
            json={"name": "BadNeg", "country": "Japan", "spend_share": -5},
        ).status_code == 422
        assert client.post(
            "/api/suppliers",
            json={"name": "BadOver", "country": "Japan", "spend_share": 105},
        ).status_code == 422

        r1 = client.post(
            "/api/suppliers",
            json={"name": "Tokyo Parts", "country": "Japan", "city": "Tokyo", "category": "parts", "spend_share": 60},
        )
        assert r1.status_code == 201
        sid = r1.json()["id"]

        # Duplicate name -> 409
        assert client.post(
            "/api/suppliers",
            json={"name": "tokyo parts", "country": "Japan", "spend_share": 10},
        ).status_code == 409

        # Cumulative spend > 100 -> 422
        assert client.post(
            "/api/suppliers",
            json={"name": "Osaka Motors", "country": "Japan", "spend_share": 50},
        ).status_code == 422

        # Update + read + delete
        r_upd = client.put(
            f"/api/suppliers/{sid}",
            json={"name": "Tokyo Parts", "country": "Japan", "city": "Osaka", "category": "auto", "spend_share": 55},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["spend_share"] == 55.0
        assert len(client.get("/api/suppliers").json()) == 1
        assert client.delete(f"/api/suppliers/{sid}").status_code == 204
        assert client.get("/api/suppliers").json() == []


def test_route_via_suez_flagged_on_egypt_and_red_sea_events(disable_ollama):
    _seed_news("Missile attack threatens ships in Red Sea", "high", "Middle East", "war")
    _seed_news("Steady trade in France", "low", "France", "politics")

    with TestClient(app) as client:
        r = client.post(
            "/api/routes",
            json={"origin": "Shanghai", "destination": "France", "via_points": ["Suez Canal"]},
        )
        assert r.status_code == 201
        rid = r.json()["id"]

        exp = client.get("/api/exposure").json()
        assert exp["flagged_routes"] == 1
        route = exp["routes"][0]
        assert route["risk"] == "high"
        assert route["flagged_via"] == ["Suez Canal"]

        assert client.delete(f"/api/routes/{rid}").status_code == 204


def test_csv_import_and_ten_supplier_demo_file(disable_ollama):
    _seed_news("Typhoon hits Taiwan semiconductor hubs", "high", "Taiwan", "weather")
    _seed_news("Flood halts Yangtze port in China", "high", "China", "weather")
    _seed_news("Port congestion slows Mumbai cranes in India", "medium", "India", "transport")

    with TestClient(app) as client:
        bad_csv = (
            "name,country,city,category,spend_share\n"
            "Valid One,Germany,Hamburg,logistics,10\n"
            "Malformed Share,Japan,Tokyo,chips,not_a_number\n"
            "Over Hundred,France,Lyon,materials,150\n"
        )
        res = client.post("/api/suppliers/import", json={"csv_text": bad_csv}).json()
        assert res["imported"] == 1
        assert res["skipped"] == 2
        assert len(res["errors"]) == 2
        client.delete(f"/api/suppliers/{res['suppliers'][0]['id']}")

        demo = client.post("/api/suppliers/demo").json()
        assert demo["imported"] == 10
        assert demo["skipped"] == 0

        exp = client.get("/api/exposure").json()
        assert exp["total_spend_share"] == 100.0
        # Taiwan (18%) + China (15%) = 33% in high-risk regions
        assert exp["exposure_score"] == 33.0
        assert exp["flagged_suppliers"] == 2
