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
{{"risk":"high","category":"weather","country":"China","reason":"Flooding disrupts port cargo."}}

Rules:
- risk: one of high, medium, low (low = good news, recovery, or no disruption)
- category: one of weather, war, transport, politics
- country: the main country/region mentioned ("Global" if unclear)
- reason: 1 short sentence explaining the classification

Examples:
Headline: Major flood disrupts Yangtze River ports in China
JSON: {{"risk":"high","category":"weather","country":"China","reason":"Severe flooding disrupts Chinese river port operations."}}

Headline: Port congestion eases after new shift agreement in Los Angeles
JSON: {{"risk":"low","category":"transport","country":"United States","reason":"New labor agreement eases congestion at US port."}}

Headline: New tariff policy threatens electronics trade in Vietnam
JSON: {{"risk":"medium","category":"politics","country":"Vietnam","reason":"Tariff policy creates moderate trade disruption risk for Vietnam."}}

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
    reason = str(data.get("reason", "")).strip()
    return {
        "risk":        risk if risk in RISKS else rules["risk"],
        "category":    cat if cat in CATEGORIES else rules["category"],
        "country":     country,
        "method":      "ollama",
        "explanation": reason or rules["explanation"],
    }


# ──────────────────────── rule-based fallback ────────────────────────

def _words(*stems: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(stems) + r")\b", re.I)


_WEATHER = _words(
    "flood\\w*", "typhoon\\w*", "hurricane\\w*", "earthquake\\w*", "wildfire\\w*",
    "storm\\w*", "drought\\w*", "monsoon\\w*", "cyclone\\w*", "tsunami\\w*", "heatwave\\w*",
    "weather", "winter", "clear\\s+skies", "rain\\w*",
)
_WAR = _words(
    "war", "conflict\\w*", "military", "attack\\w*", "missile\\w*", "invasion",
    "cyber\\s*attack\\w*", "cyber\\s*intrusion\\w*", "cybersecurity", "cyber",
    "ransomware", "drone\\s*strike\\w*", "shelling", "blockade\\w*", "troops",
    "airstrike\\w*", "truce", "ceasefire", "peace", "security\\s+(?:alert|blockade)\\w*",
)
_TRANSPORT = _words(
    "strike\\w*", "ports?", "shipping", "logistics", "transport\\w*", "freight",
    "container\\w*", "canal", "congestion", "rail\\w*", "trucking", "airline\\w*",
    "berths?", "warehouse\\w*", "cargo",
)
_POLITICS = _words(
    "sanction\\w*", "tariff\\w*", "trade", "election\\w*", "reform\\w*", "regulation\\w*",
    "regulatory", "customs", "bans?", "banned", "banning", "embargo\\w*", "political",
    "agreement\\w*", "policy", "quotas?", "unrest",
)
_NEGATIVE = _words(
    "disrupt\\w*", "threaten\\w*", "delay\\w*", "halt\\w*", "block(?:s|ed|ing|ade)?", "shut\\w*",
    "hits?", "hitting", "crisis", "shortage\\w*", "surge\\w*", "collapse\\w*", "suspend\\w*",
    "strike\\w*", "slow\\w*", "bottleneck\\w*", "paralyz\\w*", "grounding", "strain\\w*",
    "tighten\\w*", "unrest", "damage\\w*", "stall\\w*",
)
_SOFTEN = _words(
    "smoke", "minor", "weaken\\w*", "lift(?:s|ed|ing)?", "cleanup", "escort",
    "downgraded", "partially", "persist",
)
_POSITIVE = _words(
    "boost\\w*", "improv\\w*", "eas(?:e|es|ed|ing)", "restor\\w*", "resum\\w*",
    "recover\\w*", "accelerat\\w*", "reopen\\w*", "breakthrough", "steady", "stable",
    "stabiliz\\w*", "clear(?:s|ed|ing)?", "expands?", "expansion", "drop\\w*",
    "upgrade\\w*", "resilience", "balanced", "approval", "peace", "favorable",
    "mild", "clear\\s+skies", "zero\\s+disruptions?", "normal",
)
_CLEAR_GOOD = _words(
    "favorable", "mild", "clear\\s+skies", "peace", "upgrade\\w*", "resilience",
    "expands?", "boost\\w*", "accelerates?",
)


def _fallback(headline: str) -> dict:
    h = headline or ""
    weather_m = _WEATHER.findall(h)
    war_m = _WAR.findall(h)
    transport_m = _TRANSPORT.findall(h)
    politics_m = _POLITICS.findall(h)
    neg_m = _NEGATIVE.findall(h)
    soft_m = _SOFTEN.findall(h)
    pos_m = _POSITIVE.findall(h)
    clear_good_m = _CLEAR_GOOD.findall(h)

    weather, war = bool(weather_m), bool(war_m)
    transport, politics = bool(transport_m), bool(politics_m)
    # "zero disruptions" shouldn't count "disruptions" as negative.
    effective_neg = [w for w in neg_m if not re.search(rf"\bzero\s+{re.escape(w)}\b", h, re.I)]
    neg, pos = bool(effective_neg), bool(pos_m)

    # Strong politics cues win over incidental transport nouns (e.g. customs/policy/regulatory + port/import).
    strong_politics = bool(re.search(r"\b(?:politic\w*|policy|regulat\w*|customs|tariff\w*|sanction\w*|embargo\w*|bans?|banned|trade\s+(?:agreement|deal|pact|dispute|summit))\b", h, re.I))
    if weather:
        category = "weather"
        cat_kw = weather_m
    elif war:
        category = "war"
        cat_kw = war_m
    elif strong_politics:
        category = "politics"
        cat_kw = politics_m
    elif transport:
        category = "transport"
        cat_kw = transport_m
    elif politics:
        category = "politics"
        cat_kw = politics_m
    else:
        category = "transport"
        cat_kw = []

    hazard = bool(
        re.search(
            r"\b(?:flood|typhoon|hurricane|earthquake|wildfire|storm|drought|monsoon|cyclone|tsunami|heatwave|war|conflict|military|attack|missile|invasion|cyber\s*attack|cyber\s*intrusion|ransomware|drone\s*strike|shelling|blockade|troops|airstrike|strike)\w*\b",
            h,
            re.I,
        )
    )
    softened = bool(soft_m) or (category == "weather" and bool(re.search(r"\bslow\w*\b", h, re.I)) and not re.search(r"\b(?:halt|shut|slam|wash|damage|force)\w*\b", h, re.I))

    if hazard and not pos and not softened:
        risk = "high"
    elif hazard and clear_good_m and not effective_neg:
        risk = "low"
    elif hazard or (neg and not pos):
        risk = "medium"
    elif pos:
        risk = "low"
    else:
        risk = "low" if not (transport or politics) else "medium"

    country = find_country_in_text(h)
    reasons = []
    if cat_kw:
        uniq = list(dict.fromkeys(k.lower() for k in cat_kw))[:3]
        reasons.append(f"Matched {category} keywords ({', '.join(uniq)})")
    else:
        reasons.append(f"Defaulted to {category} (no specific domain keyword matched)")
    if risk == "high":
        reasons.append("active hazard/disruption without mitigating signals")
    elif hazard and (pos or softened):
        signals = list(dict.fromkeys(k.lower() for k in (pos_m + soft_m)))[:2]
        reasons.append(f"hazard moderated by easing/softening signal ({', '.join(signals) or 'moderate phrasing'})")
    elif effective_neg and not pos:
        uniq_n = list(dict.fromkeys(k.lower() for k in effective_neg))[:2]
        reasons.append(f"disruption indicator ({', '.join(uniq_n)})")
    elif pos:
        uniq_p = list(dict.fromkeys(k.lower() for k in pos_m))[:2]
        reasons.append(f"positive/stabilizing signal ({', '.join(uniq_p)})")
    else:
        reasons.append("neutral wording")
    reasons.append(f"region: {country}")

    return {
        "risk": risk,
        "category": category,
        "country": country,
        "method": "rules",
        "explanation": "; ".join(reasons),
    }
