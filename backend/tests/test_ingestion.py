from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services import ingestion_service, news_service, risk_engine
from app.services.dedup_service import are_similar
from app.services.sources import Source, parse_gdelt_json, parse_rss_xml

FIXTURES = Path(__file__).parent / "fixtures"


class _StubSource(Source):
    def __init__(self, name: str, items: list[dict] | None = None, fail: bool = False, **kwargs):
        super().__init__(name=name, **kwargs)
        self._items = items or []
        self._fail = fail
        self.calls = 0

    def _fetch_impl(self):
        self.calls += 1
        if self._fail:
            raise RuntimeError(f"{self.name} upstream timeout")
        return list(self._items)


def test_rss_and_gdelt_parsers_from_saved_fixtures():
    rss_xml = (FIXTURES / "sample_rss.xml").read_text(encoding="utf-8")
    rss_items = parse_rss_xml(rss_xml, source_name="rss:maritime")
    assert len(rss_items) == 2
    assert rss_items[0] == {
        "title": "Major flood disrupts Yangtze River ports in China",
        "source": "rss:maritime",
        "url": "https://example.com/news/yangtze-flood",
        "time": "2026-12-04",
    }

    atom_xml = """<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Port congestion eases in Singapore</title>
        <link href="https://example.com/atom/sg" />
        <updated>2026-12-04T10:00:00Z</updated>
      </entry>
    </feed>"""
    atom_items = parse_rss_xml(atom_xml, source_name="rss:atom")
    assert len(atom_items) == 1
    assert atom_items[0]["title"] == "Port congestion eases in Singapore"
    assert atom_items[0]["time"] == "2026-12-04"

    gdelt_payload = json.loads((FIXTURES / "sample_gdelt.json").read_text(encoding="utf-8"))
    gdelt_items = parse_gdelt_json(gdelt_payload)
    assert len(gdelt_items) == 2
    assert gdelt_items[0]["source"] == "gdelt:maritime-news.example"
    assert gdelt_items[0]["time"] == "2026-12-04"


def test_five_paraphrases_collapse_to_one_cluster_and_unrelated_stay_separate(disable_ollama):
    paraphrases = [
        {"title": "Major flood disrupts Yangtze River ports in China - Reuters", "source": "reuters"},
        {"title": "Yangtze River ports disrupted by major flooding in China", "source": "bloomberg"},
        {"title": "China Yangtze River ports face severe disruption amid floods | FT", "source": "ft"},
        {"title": "Flooding shuts cargo operations at Yangtze River ports in China", "source": "gcaptain"},
        {"title": "Severe flood hits Yangtze ports across China delaying freight", "source": "loadstar"},
    ]
    unrelated = [
        {"title": "New tariff policy threatens electronics trade in Vietnam", "source": "cnbc"},
        {"title": "Earthquake disrupts global supply chains in Germany", "source": "bbc"},
    ]

    inserted = ingestion_service.run_fetch_cycle(headlines=paraphrases + unrelated)
    assert inserted == 7

    news = risk_engine.get_enriched_news(limit=30)
    assert len(news) == 3  # 1 cluster for Yangtze flood + 2 separate events
    flood_cluster = next(n for n in news if "Yangtze" in n["title"])
    assert flood_cluster["source_count"] == 5

    # Risk aggregation counts each real-world cluster once.
    risks = risk_engine.calculate_risk(limit=30)
    china = next(r for r in risks if r["country"] == "China")
    assert china["total_events"] == 1


def test_different_hazards_in_same_country_do_not_collapse():
    assert not are_similar(
        "Flooding disrupts global supply chains in China",
        "Earthquake disrupts global supply chains in China",
    )
    assert not are_similar(
        "Flooding disrupts global supply chains in China",
        "Flooding disrupts global supply chains in Germany",
    )


def test_failing_source_isolated_and_reported_in_status(disable_ollama, monkeypatch):
    bad = _StubSource("rss:broken", fail=True, min_interval_s=0, cache_ttl_s=0)
    good = _StubSource(
        "rss:healthy",
        items=[{"title": "Dock strike hits Rotterdam terminal", "source": "rss:healthy", "url": "", "time": "2026-12-04"}],
        min_interval_s=0,
        cache_ttl_s=0,
    )
    monkeypatch.setattr(news_service, "build_default_sources", lambda: [bad, good])

    items = news_service.fetch_headlines()
    assert len(items) == 1
    assert items[0]["title"] == "Dock strike hits Rotterdam terminal"

    with TestClient(app) as client:
        st = client.get("/api/status").json()
        by_name = {s["name"]: s for s in st["sources"]}
        assert by_name["rss:broken"]["status"] == "error"
        assert "upstream timeout" in by_name["rss:broken"]["error"]
        assert by_name["rss:healthy"]["status"] == "ok"
        assert by_name["rss:healthy"]["items"] == 1


def test_source_cache_and_rate_limit():
    cached_src = _StubSource(
        "rss:cached",
        items=[{"title": "A", "source": "s", "url": "", "time": "2026-12-04"}],
        min_interval_s=60.0,
        cache_ttl_s=300.0,
    )
    assert len(cached_src.fetch()) == 1
    assert len(cached_src.fetch()) == 1
    assert cached_src.calls == 1
    assert cached_src.status()["status"] == "cached"

    rl_src = _StubSource(
        "rss:ratelimit",
        items=[{"title": "B", "source": "s", "url": "", "time": "2026-12-04"}],
        min_interval_s=60.0,
        cache_ttl_s=0.0,
    )
    assert len(rl_src.fetch()) == 1
    assert len(rl_src.fetch()) == 1
    assert rl_src.calls == 1
    assert rl_src.status()["status"] == "rate_limited"


def test_dedup_precision_across_fifty_sample_clusters(disable_ollama):
    """Verify clustering precision across the first 50 sample headlines."""
    sample = json.loads((Path(__file__).resolve().parents[1] / "app" / "data" / "sample_news.json").read_text())[:50]
    ingestion_service.run_fetch_cycle(limit=50, headlines=[{"title": s["title"], "source": "sample"} for s in sample])
    clustered = risk_engine.get_enriched_news(limit=100)
    # Distinct synthetic events in sample_news.json[:50] should not erroneously collapse together.
    assert len(clustered) >= 46
