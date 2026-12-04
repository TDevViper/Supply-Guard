"""Headline classification: local Ollama model first, rule-based fallback second.

Every result carries ``method`` ("ollama" or "rules") so the UI can be honest
about how a headline was classified.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from dotenv import load_dotenv

from app.services.geo import canonical_country, find_country_in_text

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "phi3:mini")
OLLAMA_TIMEOUT  = float(os.getenv("OLLAMA_TIMEOUT", "60"))
OLLAMA_WORKERS  = int(os.getenv("OLLAMA_WORKERS", "4"))
RETRY_AFTER_S   = 60          # after a connection failure, skip Ollama for this long

RISKS      = ("high", "medium", "low")
CATEGORIES = ("weather", "war", "transport", "politics")

PROMPT_TEMPLATE = """\
Classify this supply chain news headline and return ONLY valid JSON.

Output format:
{{"risk":"high","category":"weather","country":"China"}}

Rules:
- risk: one of high, medium, low (low = good news or no disruption)
- category: one of weather, war, transport, politics
- country: the main country/region mentioned ("Global" if unclear)

Headline: {headline}

JSON:"""

_session = requests.Session()
_cache: dict[str, dict] = {}
_cache_lock = threading.Lock()
_ollama_down_until = 0.0
_CACHE_MAX = 5000


# ─────────────────────────── public API ───────────────────────────

def classify_headline(headline: str) -> dict:
    """Return {"risk","category","country","method"} for one headline (cached)."""
    headline = (headline or "").strip()
    with _cache_lock:
        hit = _cache.get(headline)
    if hit:
        return dict(hit)

    result = _classify_with_ollama(headline) or _fallback(headline)

    with _cache_lock:
        if len(_cache) >= _CACHE_MAX:
            _cache.clear()
        _cache[headline] = result
    return dict(result)


def classify_many(headlines: list[str]) -> list[dict]:
    """Classify several headlines concurrently, preserving order."""
    if not headlines:
        return []
    with ThreadPoolExecutor(max_workers=max(1, OLLAMA_WORKERS)) as pool:
        return list(pool.map(classify_headline, headlines))


def ollama_status() -> dict:
    return {
        "model": OLLAMA_MODEL,
        "url": OLLAMA_BASE_URL,
        "available": time.time() >= _ollama_down_until,
    }


# ───────────────────────────── Ollama ─────────────────────────────

def _classify_with_ollama(headline: str) -> dict | None:
    global _ollama_down_until
    if time.time() < _ollama_down_until:
        return None
    try:
        resp = _session.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": PROMPT_TEMPLATE.format(headline=headline),
                "stream": False,
                "format": "json",                      # force syntactically valid JSON
                "options": {"temperature": 0, "num_predict": 80},
            },
            timeout=OLLAMA_TIMEOUT,
        )
        if resp.status_code != 200:
            print(f"[Ollama] HTTP {resp.status_code}: {resp.text[:200]}")
            return None
        raw = resp.json().get("response", "").strip()
        start, end = raw.find("{"), raw.rfind("}") + 1
        if start == -1 or end <= start:
            print(f"[Ollama] no JSON in response: {raw[:120]!r}")
            return None
        return _normalise(json.loads(raw[start:end]), headline)
    except requests.exceptions.ConnectionError:
        _ollama_down_until = time.time() + RETRY_AFTER_S
        print(f"[Ollama] cannot connect to {OLLAMA_BASE_URL}; using rules for {RETRY_AFTER_S}s")
    except requests.exceptions.Timeout:
        print("[Ollama] request timed out")
    except Exception as e:  # malformed JSON etc.
        print(f"[Ollama] failed: {e}")
    return None


def _normalise(data: dict, headline: str) -> dict:
    """Never trust model output: coerce to allowed values, fill gaps from rules."""
    rules = _fallback(headline)
    risk = str(data.get("risk", "")).strip().lower()
    cat  = str(data.get("category", "")).strip().lower()
    country = canonical_country(str(data.get("country", "")))
    if country == "Global":                 # model shrugged: try the text itself
        country = rules["country"]
    return {
        "risk":     risk if risk in RISKS else rules["risk"],
        "category": cat if cat in CATEGORIES else rules["category"],
        "country":  country,
        "method":   "ollama",
    }


# ──────────────────────── rule-based fallback ────────────────────────

def _words(*stems: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(stems) + r")\b", re.I)

_WEATHER = _words("flood\\w*", "typhoon\\w*", "hurricane\\w*", "earthquake\\w*", "wildfire\\w*",
                  "storm\\w*", "drought\\w*", "monsoon\\w*", "cyclone\\w*", "tsunami\\w*", "heatwave\\w*")
_WAR     = _words("war", "conflict\\w*", "military", "attack\\w*", "missile\\w*", "invasion",
                  "cyber\\s*attack\\w*", "cyber", "blockade\\w*", "troops", "airstrike\\w*")
_TRANSPORT = _words("strike\\w*", "ports?", "shipping", "logistics", "transport\\w*", "freight",
                    "container\\w*", "canal", "congestion", "rail\\w*", "trucking", "airline\\w*")
_POLITICS = _words("sanction\\w*", "tariff\\w*", "trade", "election\\w*", "reform\\w*", "regulation\\w*",
                   "bans?", "banned", "banning", "embargo\\w*", "political", "agreement\\w*", "policy")
_NEGATIVE = _words("disrupt\\w*", "threaten\\w*", "delay\\w*", "halt\\w*", "block(?:s|ed|ing|ade)?", "shut\\w*",
                   "hits?", "hitting", "crisis", "shortage\\w*", "surge\\w*", "collapse\\w*", "suspend\\w*", "strike\\w*")
_POSITIVE = _words("boost\\w*", "improv\\w*", "eas(?:e|es|ed|ing)", "restor\\w*", "resum\\w*",
                   "recover\\w*", "accelerat\\w*", "reopen\\w*", "breakthrough")


def _fallback(headline: str) -> dict:
    h = headline or ""
    weather, war = bool(_WEATHER.search(h)), bool(_WAR.search(h))
    transport, politics = bool(_TRANSPORT.search(h)), bool(_POLITICS.search(h))
    neg, pos = bool(_NEGATIVE.search(h)), bool(_POSITIVE.search(h))

    category = ("weather" if weather else "war" if war else
                "transport" if transport else "politics" if politics else "transport")
    hazard = weather or war or bool(re.search(r"\bstrike", h, re.I))

    if hazard and not pos:
        risk = "high"
    elif hazard or (neg and not pos):
        risk = "medium"
    elif pos:
        risk = "low"
    else:
        risk = "low" if not (transport or politics) else "medium"

    return {"risk": risk, "category": category,
            "country": find_country_in_text(h), "method": "rules"}
