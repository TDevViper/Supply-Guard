"""Title normalization and similarity-based headline clustering."""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from app.services.geo import find_country_in_text

_ATTR_RE = re.compile(r"\s+(?:-|—|–|\|)\s+[A-Z0-9][A-Za-z0-9 .&'-]{1,40}$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")

_STOPWORDS = frozenset({
    "a", "an", "the", "in", "on", "at", "to", "of", "for", "and", "or", "by",
    "as", "with", "from", "amid", "after", "over", "under", "near", "across",
    "into", "around", "about", "new", "more", "say", "says", "said", "report",
    "reports", "reported", "face", "faces", "facing", "hit", "hits",
})

_EVENT_TOPICS: list[tuple[str, re.Pattern[str]]] = [
    ("flood", re.compile(r"\bflood\w*\b")),
    ("earthquake", re.compile(r"\bearthquake\w*\b")),
    ("wildfire", re.compile(r"\bwildfire\w*\b")),
    ("storm", re.compile(r"\b(?:typhoon|hurricane|cyclone|storm)\w*\b")),
    ("drought", re.compile(r"\bdrought\w*\b")),
    ("strike", re.compile(r"\bstrik\w*\b")),
    ("cyber", re.compile(r"\bcyber\w*\b")),
    ("war", re.compile(r"\b(?:war|airstrike|missile|invasion|blockade|conflict)\w*\b")),
    ("tariff", re.compile(r"\btariff\w*\b")),
    ("sanction", re.compile(r"\bsanction\w*\b")),
    ("ban", re.compile(r"\b(?:ban|bans|banned|banning|embargo)\w*\b")),
    ("congestion", re.compile(r"\bcongestion\b")),
    ("energy", re.compile(r"\benergy\s+crisis\b")),
    ("slowdown", re.compile(r"\bslowdown\b")),
    ("trade_agreement", re.compile(r"\btrade\s+agreement\b")),
    ("political_reform", re.compile(r"\bpolitical\s+reform\b")),
    ("ai_regulation", re.compile(r"\bai\s+regulation\b")),
    ("climate_summit", re.compile(r"\bclimate\s+summit\b")),
    ("space_mission", re.compile(r"\bspace\s+mission\b")),
    ("startup_funding", re.compile(r"\bstartup\s+funding\b")),
    ("tech_breakthrough", re.compile(r"\btech\s+breakthrough\b")),
    ("healthcare", re.compile(r"\bhealthcare\b")),
]


def _stem(word: str) -> str:
    for suffix in ("tions", "tion", "ings", "ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def normalize_title(title: str) -> str:
    """Strip trailing publisher attributions, punctuation, and extra whitespace."""
    cleaned = _ATTR_RE.sub("", (title or "").strip())
    cleaned = _NON_ALNUM_RE.sub(" ", cleaned.lower())
    return " ".join(cleaned.split())


def content_tokens(title: str) -> set[str]:
    norm = normalize_title(title)
    return {_stem(tok) for tok in norm.split() if tok not in _STOPWORDS and len(tok) > 1}


def _topic_tags(norm_title: str) -> set[str]:
    return {name for name, pat in _EVENT_TOPICS if pat.search(norm_title)}


def similarity_score(title_a: str, title_b: str) -> float:
    """Return 0.0..1.0 similarity between two headlines with entity/topic guards."""
    norm_a, norm_b = normalize_title(title_a), normalize_title(title_b)
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 1.0

    # Guard 1: different named countries/places are distinct events.
    country_a, country_b = find_country_in_text(title_a), find_country_in_text(title_b)
    if country_a != "Global" and country_b != "Global" and country_a != country_b:
        return 0.0

    # Guard 2: disjoint explicit event topics (e.g. flood vs earthquake) stay separate.
    topics_a, topics_b = _topic_tags(norm_a), _topic_tags(norm_b)
    if topics_a and topics_b and not (topics_a & topics_b):
        return 0.0

    tok_a, tok_b = content_tokens(title_a), content_tokens(title_b)
    if not tok_a or not tok_b:
        return SequenceMatcher(None, norm_a, norm_b).ratio()

    shared = tok_a & tok_b
    union = tok_a | tok_b
    jaccard = len(shared) / len(union)
    containment = len(shared) / min(len(tok_a), len(tok_b))
    seq = SequenceMatcher(None, norm_a, norm_b).ratio()

    if len(shared) >= 4 and containment >= 0.55:
        return max(jaccard, containment)
    if len(shared) >= 3 and jaccard >= 0.45:
        return max(jaccard, seq)
    if jaccard >= 0.35:
        return 0.6 * jaccard + 0.4 * seq
    return min(0.45, 0.7 * jaccard + 0.3 * seq)


def are_similar(title_a: str, title_b: str, threshold: float = 0.55) -> bool:
    return similarity_score(title_a, title_b) >= threshold


def find_matching_cluster(
    title: str,
    existing: list[tuple[int, str]],
    threshold: float = 0.55,
) -> int | None:
    """Return the cluster_id of the best matching representative headline, or None."""
    best_cluster: int | None = None
    best_score = 0.0
    for cluster_id, rep_title in existing:
        score = similarity_score(title, rep_title)
        if score >= threshold and score > best_score:
            best_score = score
            best_cluster = cluster_id
    return best_cluster
