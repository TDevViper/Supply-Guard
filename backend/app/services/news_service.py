"""Multi-source headline fetching with per-source isolation and sample fallback."""
from __future__ import annotations

import os
import threading

from dotenv import load_dotenv

from app.services.sources import SampleSource, Source, build_default_sources

load_dotenv()

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "").strip()
NEWS_CACHE_TTL = int(os.getenv("NEWS_CACHE_TTL", "300"))

_lock = threading.Lock()
_last_source = "sample"
_last_statuses: list[dict] = []
_sample_source = SampleSource()


def fetch_from_sources(sources: list[Source] | None = None, fallback_to_sample: bool = True) -> list[dict]:
    """Fetch headlines from all configured sources independently.

    A failing source logs its error and status without breaking other sources.
    Falls back to sample_news.json when no live headlines are returned.
    """
    global _last_source, _last_statuses

    active = sources if sources is not None else build_default_sources()
    collected: list[dict] = []
    statuses: list[dict] = []
    used_sources: list[str] = []

    for src in active:
        try:
            items = src.fetch()
            statuses.append(src.status())
            if items:
                collected.extend(items)
                used_sources.append(src.name)
        except Exception as exc:
            print(f"[NewsService] source '{src.name}' failed: {exc}")
            statuses.append(src.status())

    if not collected and fallback_to_sample:
        collected = _sample_source.fetch()
        statuses.append(_sample_source.status())
        mode = "sample"
    elif "newsapi" in used_sources and len(used_sources) == 1:
        mode = "newsapi"
    elif used_sources:
        mode = "newsapi" if "newsapi" in used_sources else "rss"
    else:
        mode = "sample"

    with _lock:
        _last_source = mode
        _last_statuses = statuses

    return collected


def fetch_headlines() -> list[dict]:
    """Headlines from live sources (NewsAPI / RSS / GDELT), or sample_news.json."""
    return fetch_from_sources()


def news_source() -> str:
    with _lock:
        return _last_source


def sources_status() -> list[dict]:
    with _lock:
        return [dict(s) for s in _last_statuses]
