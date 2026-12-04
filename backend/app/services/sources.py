"""Pluggable headline sources with rate limiting, caching, and offline parsers."""
from __future__ import annotations

import json
import os
import threading
import time
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TypedDict

import requests

SAMPLE_PATH = Path(__file__).parent.parent / "data" / "sample_news.json"

SUPPLY_KEYWORDS = (
    "supply chain OR port OR shipping OR logistics OR trade "
    "OR factory OR flood OR strike OR earthquake OR tariff"
)

DEFAULT_RSS_FEEDS: list[tuple[str, str]] = [
    ("gcaptain", "https://gcaptain.com/feed/"),
    ("loadstar", "https://theloadstar.com/feed/"),
    ("supplychaindive", "https://www.supplychaindive.com/feeds/news/"),
]


class RawHeadline(TypedDict):
    title: str
    source: str
    url: str
    time: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _format_pub_date(raw: str | None) -> str:
    text = (raw or "").strip()
    if not text:
        return "recent"
    # GDELT format: 20261204T093000Z
    if len(text) >= 8 and text[:8].isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    # ISO format: 2026-12-04...
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    try:
        return parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError):
        return text[:20]


def parse_rss_xml(xml_text: str, source_name: str) -> list[RawHeadline]:
    """Parse RSS 2.0 (<item>) or Atom (<entry>) XML without external dependencies."""
    root = ET.fromstring(xml_text)
    items: list[RawHeadline] = []

    # RSS 2.0
    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        if not title:
            continue
        link = (node.findtext("link") or "").strip()
        pub = _format_pub_date(node.findtext("pubDate") or node.findtext("dc:date"))
        items.append({"title": title, "source": source_name, "url": link, "time": pub})

    if items:
        return items

    # Atom fallback (handles default XML namespace)
    for node in root.iter():
        if not node.tag.endswith("entry"):
            continue
        title = ""
        link = ""
        pub_raw = ""
        for child in node:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "title":
                title = (child.text or "").strip()
            elif tag == "link" and not link:
                link = (child.attrib.get("href") or child.text or "").strip()
            elif tag in ("published", "updated") and not pub_raw:
                pub_raw = child.text or ""
        if title:
            items.append({"title": title, "source": source_name, "url": link, "time": _format_pub_date(pub_raw)})

    return items


def parse_gdelt_json(payload: dict, source_name: str = "gdelt") -> list[RawHeadline]:
    """Parse GDELT DOC 2.0 ArtList JSON response."""
    items: list[RawHeadline] = []
    for art in payload.get("articles", []) or []:
        title = (art.get("title") or "").strip()
        if not title:
            continue
        domain = (art.get("domain") or "").strip()
        src = f"{source_name}:{domain}" if domain else source_name
        items.append({
            "title": title,
            "source": src,
            "url": (art.get("url") or "").strip(),
            "time": _format_pub_date(art.get("seendate")),
        })
    return items


class Source(ABC):
    """Base headline source with per-source rate limit, TTL cache, and status tracking."""

    def __init__(self, name: str, min_interval_s: float = 60.0, cache_ttl_s: float = 300.0):
        self.name = name
        self.min_interval_s = min_interval_s
        self.cache_ttl_s = cache_ttl_s
        self._lock = threading.Lock()
        self._last_attempt_at = 0.0
        self._cache_at = 0.0
        self._cache_items: list[RawHeadline] = []
        self._status: dict = {
            "name": name,
            "status": "idle",
            "items": 0,
            "error": None,
            "updated_at": None,
        }

    @abstractmethod
    def _fetch_impl(self) -> list[RawHeadline]:
        raise NotImplementedError

    def status(self) -> dict:
        with self._lock:
            return dict(self._status)

    def fetch(self) -> list[RawHeadline]:
        now = time.monotonic()
        with self._lock:
            if self._cache_items and (now - self._cache_at) < self.cache_ttl_s:
                self._status.update(status="cached", items=len(self._cache_items))
                return list(self._cache_items)
            if self._last_attempt_at and (now - self._last_attempt_at) < self.min_interval_s:
                self._status.update(status="rate_limited", items=len(self._cache_items))
                return list(self._cache_items)
            self._last_attempt_at = now

        try:
            items = self._fetch_impl()
            with self._lock:
                self._cache_items = list(items)
                self._cache_at = time.monotonic()
                self._status = {
                    "name": self.name,
                    "status": "ok",
                    "items": len(items),
                    "error": None,
                    "updated_at": _now_iso(),
                }
            return list(items)
        except Exception as exc:
            with self._lock:
                self._status = {
                    "name": self.name,
                    "status": "error",
                    "items": len(self._cache_items),
                    "error": str(exc),
                    "updated_at": _now_iso(),
                }
            raise


class SampleSource(Source):
    def __init__(self, path: Path = SAMPLE_PATH):
        super().__init__(name="sample", min_interval_s=0.0, cache_ttl_s=0.0)
        self.path = path

    def _fetch_impl(self) -> list[RawHeadline]:
        with open(self.path, encoding="utf-8") as f:
            items = json.load(f)
        return [
            {
                "title": i["title"],
                "source": "sample",
                "url": i.get("url", ""),
                "time": i.get("time", "sample"),
            }
            for i in items
        ]


class NewsAPISource(Source):
    def __init__(self, api_key: str, cache_ttl_s: float = 300.0):
        super().__init__(name="newsapi", min_interval_s=60.0, cache_ttl_s=cache_ttl_s)
        self.api_key = api_key.strip()

    def _fetch_impl(self) -> list[RawHeadline]:
        if not self.api_key:
            return []
        res = requests.get(
            "https://newsapi.org/v2/everything",
            params={
                "q": SUPPLY_KEYWORDS,
                "language": "en",
                "pageSize": 50,
                "sortBy": "publishedAt",
                "apiKey": self.api_key,
            },
            timeout=10,
        )
        res.raise_for_status()
        return [
            {
                "title": a["title"].strip(),
                "source": (a.get("source") or {}).get("name", "") or "newsapi",
                "url": (a.get("url") or "").strip(),
                "time": (a.get("publishedAt") or "")[:10] or "recent",
            }
            for a in res.json().get("articles", [])
            if a.get("title") and a["title"] != "[Removed]"
        ]


class RSSSource(Source):
    def __init__(self, name: str, url: str, min_interval_s: float = 120.0, cache_ttl_s: float = 300.0):
        super().__init__(name=name, min_interval_s=min_interval_s, cache_ttl_s=cache_ttl_s)
        self.url = url

    def _fetch_impl(self) -> list[RawHeadline]:
        res = requests.get(self.url, headers={"User-Agent": "SupplyGuard/1.0"}, timeout=8)
        res.raise_for_status()
        return parse_rss_xml(res.text, source_name=self.name)


class GDELTSource(Source):
    def __init__(self, min_interval_s: float = 120.0, cache_ttl_s: float = 300.0):
        super().__init__(name="gdelt", min_interval_s=min_interval_s, cache_ttl_s=cache_ttl_s)

    def _fetch_impl(self) -> list[RawHeadline]:
        res = requests.get(
            "https://api.gdeltproject.org/api/v2/doc/doc",
            params={
                "query": "(supply chain OR shipping OR port strike OR flood OR tariff) sourcelang:english",
                "mode": "ArtList",
                "maxrecords": 30,
                "format": "json",
            },
            timeout=8,
        )
        res.raise_for_status()
        return parse_gdelt_json(res.json(), source_name="gdelt")


def build_default_sources() -> list[Source]:
    """Assemble enabled live sources based on environment configuration."""
    if os.getenv("DISABLE_LIVE_SOURCES", "").strip().lower() in ("1", "true", "yes"):
        return []

    sources: list[Source] = []
    api_key = os.getenv("NEWS_API_KEY", "").strip()
    cache_ttl = float(os.getenv("NEWS_CACHE_TTL", "300"))
    if api_key:
        sources.append(NewsAPISource(api_key=api_key, cache_ttl_s=cache_ttl))

    feeds_env = os.getenv("RSS_FEEDS", "").strip()
    if feeds_env.lower() != "none":
        if feeds_env:
            for idx, url in enumerate([u.strip() for u in feeds_env.split(",") if u.strip()], 1):
                sources.append(RSSSource(name=f"rss-{idx}", url=url, cache_ttl_s=cache_ttl))
        else:
            for label, url in DEFAULT_RSS_FEEDS:
                sources.append(RSSSource(name=f"rss:{label}", url=url, cache_ttl_s=cache_ttl))

    if os.getenv("ENABLE_GDELT", "").strip().lower() in ("1", "true", "yes"):
        sources.append(GDELTSource(cache_ttl_s=cache_ttl))

    return sources
