import json
import os
import threading
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

NEWS_API_KEY   = os.getenv("NEWS_API_KEY", "").strip()
NEWS_CACHE_TTL = int(os.getenv("NEWS_CACHE_TTL", "300"))   # seconds; protects NewsAPI's free quota
SAMPLE_PATH    = Path(__file__).parent.parent / "data" / "sample_news.json"

SUPPLY_KEYWORDS = (
    "supply chain OR port OR shipping OR logistics OR trade "
    "OR factory OR flood OR strike OR earthquake OR tariff"
)

_cache: dict = {"at": 0.0, "items": None, "source": "sample"}
_lock = threading.Lock()


def fetch_headlines() -> list[dict]:
    """Headlines from NewsAPI (cached), or sample_news.json when there's no key / API fails."""
    if not NEWS_API_KEY:
        return _load_sample()

    with _lock:
        fresh = _cache["items"] is not None and time.time() - _cache["at"] < NEWS_CACHE_TTL
        if fresh:
            return list(_cache["items"])

    try:
        res = requests.get(
            "https://newsapi.org/v2/everything",
            params={"q": SUPPLY_KEYWORDS, "language": "en", "pageSize": 50,
                    "sortBy": "publishedAt", "apiKey": NEWS_API_KEY},
            timeout=10,
        )
        res.raise_for_status()
        items = [
            {"title": a["title"].strip(),
             "source": (a.get("source") or {}).get("name", ""),
             "url": (a.get("url") or "").strip(),
             "time": (a.get("publishedAt") or "")[:10] or "recent"}
            for a in res.json().get("articles", [])
            if a.get("title") and a["title"] != "[Removed]"
        ]
        if items:
            with _lock:
                _cache.update(at=time.time(), items=items, source="newsapi")
            return list(items)
        print("[NewsService] no articles returned; using sample data")
    except Exception as e:
        print(f"[NewsService] NewsAPI error: {e}; using stale cache or sample data")
        with _lock:
            if _cache["items"]:
                return list(_cache["items"])
    return _load_sample()


def news_source() -> str:
    return "newsapi" if (NEWS_API_KEY and _cache["items"]) else "sample"


def _load_sample() -> list[dict]:
    with open(SAMPLE_PATH, encoding="utf-8") as f:
        items = json.load(f)
    return [
        {"title": i["title"], "source": "sample", "url": i.get("url", ""), "time": i.get("time", "sample")}
        for i in items
    ]
