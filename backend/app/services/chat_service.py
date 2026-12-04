"""AI analyst chat. Uses the local Ollama model; if it's unavailable, answers
from the live risk data with simple intent rules so the feature never goes dark."""
from __future__ import annotations

import re

import requests

from app.services import nlp_service as nlp
from app.services.geo import find_country_in_text
from app.services.risk_engine import calculate_risk, get_enriched_news

CATEGORIES = ("weather", "war", "transport", "politics")
_CATEGORY_SYNONYMS = {
    "weather": ("weather", "flood", "storm", "typhoon", "hurricane", "earthquake", "wildfire", "climate", "drought", "monsoon"),
    "war": ("war", "conflict", "military", "attack", "cyber", "missile", "invasion", "blockade"),
    "transport": ("transport", "shipping", "port", "ports", "logistics", "strike", "freight", "canal", "rail", "airline"),
    "politics": ("politics", "political", "trade", "tariff", "sanction", "regulation", "policy", "embargo", "election"),
}
_RISK_ORDER = {"high": 0, "medium": 1, "low": 2}

_GREETING_RE = re.compile(
    r"^\s*(?:hi+|hey+|hello+|yo+|howdy|sup|hola|good\s+(?:morning|afternoon|evening))(?:\s+there)?\b[!.?,\s]*$", re.I
)
_SMALLTALK_RE = re.compile(
    r"^\s*(?:what'?s\s+up|whats\s+up|wassup|how\s+are\s+you|how(?:'s|\s+is)\s+it\s+going|how\s+you\s+doing)\b[?!.\s]*$", re.I
)
_THANKS_RE = re.compile(r"\b(?:thanks|thank\s+you|thx|ty|appreciate)\b", re.I)
_BYE_RE = re.compile(r"^\s*(?:bye|goodbye|see\s+ya|see\s+you|cya|later)\b[!.?\s]*$", re.I)
_HELP_RE = re.compile(r"\b(?:help|what\s+can\s+you\s+do|commands|how\s+to\s+use|options)\b", re.I)


def answer(message: str, history: list[dict]) -> dict:
    news, risks = get_enriched_news(), calculate_risk()
    reply = _ask_ollama(message, history, news, risks)
    if reply:
        return {"reply": reply, "method": "ollama"}
    return {"reply": _rule_answer(message, news, risks, history), "method": "rules"}


def _ask_ollama(message, history, news, risks) -> str | None:
    if not nlp.ollama_status()["available"]:
        return None
    system = (
        "You are a supply chain risk analyst embedded in the SupplyGuard dashboard. "
        "Answer ONLY from the data below; if it doesn't cover the question, say so. "
        "Be concise: max 4 short bullets or 3-4 sentences.\n"
        f"COUNTRY RISKS: {[{k: r[k] for k in ('country','risk','category','event','total_events')} for r in risks[:10]]}\n"
        f"HEADLINES: {[{k: n[k] for k in ('title','country','risk','category')} for n in news[:12]]}"
    )
    msgs = [{"role": "system", "content": system}]
    for m in history[-8:]:
        if m.get("role") in ("user", "assistant") and m.get("content"):
            msgs.append({"role": m["role"], "content": str(m["content"])[:1000]})
    msgs.append({"role": "user", "content": message[:1000]})
    try:
        r = nlp._session.post(
            f"{nlp.OLLAMA_BASE_URL}/api/chat",
            json={"model": nlp.OLLAMA_MODEL, "stream": False, "messages": msgs,
                  "options": {"temperature": 0.2, "num_predict": 300}},
            timeout=nlp.OLLAMA_TIMEOUT,
        )
        r.raise_for_status()
        text = r.json().get("message", {}).get("content", "").strip()
        return text or None
    except requests.exceptions.ConnectionError:
        nlp._ollama_down_until = __import__("time").time() + nlp.RETRY_AFTER_S
    except Exception as e:
        print(f"[Chat] Ollama failed: {e}")
    return None


def _detect_country(message: str, history: list[dict] | None = None) -> str | None:
    """Find a country/region in the message, or fall back to recent history on follow-ups."""
    country = find_country_in_text(message)
    if country != "Global":
        return country
    if re.search(r"\buk\b", message, re.I):
        return "United Kingdom"
    if re.search(r"\bus\b", message):
        return "United States"
    if re.search(r"\bglobal(?:ly)?\b", message, re.I):
        return "Global"
    if history and re.search(r"\b(?:more|details?|there|that\s+(?:country|region)|its)\b", message, re.I):
        for prev in reversed(history[-4:]):
            c = find_country_in_text(str(prev.get("content", "")))
            if c != "Global":
                return c
    return None


def _detect_category(q: str) -> str | None:
    for cat in CATEGORIES:
        if any(re.search(rf"\b{re.escape(kw)}\b", q) for kw in _CATEGORY_SYNONYMS[cat]):
            return cat
    return None


def _rule_answer(message: str, news: list[dict], risks: list[dict], history: list[dict] | None = None) -> str:
    text = (message or "").strip()
    if not text:
        return "Ask me about a country, a risk category (weather, war, transport, politics), or what to monitor."
    if not risks:
        return "I don't have any classified events yet. Try refreshing in a moment."

    q = text.lower()
    high = [r for r in risks if r["risk"] == "high"]
    medium = [r for r in risks if r["risk"] == "medium"]
    low = [r for r in risks if r["risk"] == "low"]

    if _GREETING_RE.match(text):
        return (
            f"Hi! I'm SupplyGuard's risk analyst. Currently {len(high)} of {len(risks)} tracked regions are at critical risk.\n"
            "Try asking:\n"
            "• \"What's the risk in India?\" (or any country)\n"
            "• \"Summarize transport risks\"\n"
            "• \"What should I monitor closely?\""
        )

    if _SMALLTALK_RE.match(text):
        top = risks[0]
        return (
            f"All systems active — tracking {len(news)} events across {len(risks)} regions "
            f"({len(high)} critical, led by {top['country']} at {top['score']}/100).\n"
            "Ask me about a specific country, category, or \"what is the biggest risk?\"."
        )

    if _THANKS_RE.search(text):
        return "You're welcome! Let me know if you'd like to check another country or risk category."

    if _BYE_RE.match(text):
        return "Goodbye! I'll keep watching the feed for new disruptions."

    if _HELP_RE.search(text):
        return (
            "Here's what I can check from the live feed:\n"
            "• Country/region risks (e.g. \"India\", \"Germany\", \"Middle East\")\n"
            "• Categories: weather, war, transport, politics\n"
            "• Risk levels: critical/high, warning/medium, or stable/low\n"
            "• Priorities: \"biggest risk\" or \"what should I monitor?\""
        )

    country = _detect_country(text, history)
    cat = _detect_category(q)

    if country:
        items = [n for n in news if n["country"] == country and (not cat or n["category"] == cat)]
        if not items:
            scope = f"{cat} " if cat else ""
            return f"No {scope}events tracked for {country} in the current {len(news)}-headline feed."
        items_sorted = sorted(items, key=lambda n: _RISK_ORDER[n["risk"]])
        summary = next((r for r in risks if r["country"] == country), None)
        header = f"{country}"
        if summary and not cat:
            c = summary["counts"]
            header += f" — {summary['risk'].upper()} (score {summary['score']}/100; {c['high']} high, {c['medium']} medium, {c['low']} low)"
        elif cat:
            header += f" ({cat})"
        lines = [f"• [{n['risk'].upper()}] {n['title']} ({n['category']})" for n in items_sorted[:3]]
        return f"{header}:\n" + "\n".join(lines)

    if cat:
        items = [n for n in news if n["category"] == cat]
        if not items:
            return f"No {cat} events in the current feed."
        worst = sorted(items, key=lambda n: _RISK_ORDER[n["risk"]])[:3]
        lines = [f"• [{n['risk'].upper()}] {n['country']}: {n['title']}" for n in worst]
        return f"{len(items)} {cat} events tracked. Most severe:\n" + "\n".join(lines)

    if re.search(r"\b(?:biggest|top|worst|most|highest|main)\b", q):
        r = risks[0]
        return (
            f"Biggest risk right now: {r['country']} ({r['risk'].upper()}, {r['category']}).\n"
            f"• {r['event']}\n• {r['total_events']} events tracked there, pressure score {r['score']}/100."
        )

    if re.search(r"\b(?:monitor|watch|focus|priorit|recommend)\b", q):
        top = sorted(risks, key=lambda r: r["score"], reverse=True)[:3]
        return "Watch these first (highest pressure score):\n" + "\n".join(
            f"• {r['country']} — score {r['score']}/100, {r['category']}" for r in top
        )

    if re.search(r"\b(?:medium|warning|elevated|moderate)\b", q):
        if not medium:
            return "No regions are currently at medium (warning) risk."
        return "Elevated (medium-risk) regions:\n" + "\n".join(
            f"• {r['country']} — score {r['score']}/100, {r['category']}" for r in medium[:6]
        )

    if re.search(r"\b(?:low|stable|safe)\b", q):
        if not low:
            return "No regions are currently rated stable (low risk)."
        return "Stable (low-risk) regions:\n" + "\n".join(
            f"• {r['country']} — score {r['score']}/100, {r['total_events']} event(s)" for r in low[:6]
        )

    if re.search(r"\b(?:critical|high|severe|countr\w*|where|region\w*)\b", q):
        if not high:
            return "No countries are at critical (high) risk in the current feed."
        return "Critical regions:\n" + "\n".join(
            f"• {r['country']} — {r['counts']['high']} high-risk event(s), {r['category']}" for r in high[:6]
        )

    if re.search(r"\b(?:summary|overview|brief|status|happening|going on|news|headlines?|events?|report)\b", q):
        cats: dict[str, int] = {}
        for n in news:
            cats[n["category"]] = cats.get(n["category"], 0) + 1
        dom = max(cats, key=cats.get)
        return (
            f"Feed summary ({len(news)} headlines across {len(risks)} regions):\n"
            f"• {len(high)} critical, {len(medium)} elevated, {len(low)} stable\n"
            f"• Most common disruption: {dom} ({cats[dom]} events)\n"
            f"• Top risk region: {risks[0]['country']} ({risks[0]['counts']['high']} high-risk, score {risks[0]['score']}/100)"
        )

    return (
        f"I didn't catch a specific region or risk topic in \"{text[:60]}\".\n"
        "Try asking about a country (e.g. \"India\", \"Germany\"), a category (weather, war, transport, politics), "
        "or \"what should I monitor?\"."
    )
