"""Country / region normalisation and coordinates (single source of truth)."""
from __future__ import annotations

COUNTRY_COORDS: dict[str, tuple[float, float]] = {
    "China":          (35.86, 104.19),
    "Taiwan":         (23.69, 120.96),
    "Japan":          (36.20, 138.25),
    "South Korea":    (35.91, 127.77),
    "India":          (20.59, 78.96),
    "Singapore":      (1.35, 103.82),
    "Vietnam":        (14.06, 108.28),
    "Indonesia":      (-0.79, 113.92),
    "Southeast Asia": (12.50, 101.90),
    "Middle East":    (29.30, 42.50),
    "Egypt":          (26.82, 30.80),
    "Turkey":         (38.96, 35.24),
    "Africa":         (8.70, 34.50),
    "Germany":        (51.16, 10.45),
    "Netherlands":    (52.13, 5.29),
    "France":         (46.23, 2.21),
    "United Kingdom": (55.38, -3.44),
    "Ukraine":        (48.37, 31.16),
    "Russia":         (61.52, 105.32),
    "Europe":         (54.50, 15.20),
    "United States":  (37.09, -95.71),
    "Mexico":         (23.63, -102.55),
    "Brazil":         (-14.23, -51.92),
    "South America":  (-8.70, -55.40),
    "Australia":      (-25.27, 133.78),
    "Global":         (None, None),   # no meaningful point on a map
}

# lower-case alias -> canonical name
_ALIASES = {
    "usa": "United States", "us": "United States", "u.s.": "United States",
    "u.s": "United States", "america": "United States",
    "united states of america": "United States", "the united states": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom", "britain": "United Kingdom",
    "great britain": "United Kingdom", "england": "United Kingdom",
    "korea": "South Korea", "republic of korea": "South Korea",
    "holland": "Netherlands", "the netherlands": "Netherlands",
    "prc": "China", "mainland china": "China", "chinese": "China",
    "german": "Germany", "ukrainian": "Ukraine", "japanese": "Japan",
    "indian": "India", "russian": "Russia", "turkish": "Turkey",
    "suez": "Egypt", "suez canal": "Egypt",
    "asia": "Southeast Asia", "south east asia": "Southeast Asia",
    "latin america": "South America",
    "unknown": "Global", "world": "Global", "worldwide": "Global", "n/a": "Global", "": "Global",
}
# well-known ports / cities / chokepoints -> country
_PLACES = {
    "rotterdam": "Netherlands", "amsterdam": "Netherlands", "hamburg": "Germany", "rhine": "Germany", "rhine river": "Germany",
    "shanghai": "China", "shenzhen": "China", "ningbo": "China", "yangtze": "China",
    "hong kong": "China", "guangzhou": "China", "beijing": "China",
    "busan": "South Korea", "yokohama": "Japan", "tokyo": "Japan", "mumbai": "India",
    "red sea": "Middle East", "strait of hormuz": "Middle East", "panama canal": "Global",
    "los angeles": "United States", "long beach": "United States", "new york": "United States",
    "kyiv": "Ukraine", "odesa": "Ukraine", "taipei": "Taiwan", "london": "United Kingdom",
}
_BY_LOWER = {k.lower(): k for k in COUNTRY_COORDS}


def canonical_country(name: str | None) -> str:
    """Map whatever the model / headline gave us to a known canonical name."""
    key = (name or "").strip().lower()
    if key in _BY_LOWER:
        return _BY_LOWER[key]
    if key in _ALIASES:
        return _ALIASES[key]
    return (name or "Global").strip().title() or "Global"


def coords_for(country: str) -> tuple[float | None, float | None]:
    return COUNTRY_COORDS.get(country, (None, None))


def find_country_in_text(text: str) -> str:
    """Best-effort country detection in free text (earliest whole-word match, longest ties)."""
    import re
    t = text.lower()
    names = [
        n for n in (list(_BY_LOWER) + list(_PLACES) + [a for a in _ALIASES if len(a) > 3])
        if n not in ("global", "world", "worldwide", "unknown", "n/a", "")
    ]
    best_pos: int | None = None
    best_len = -1
    best_country = "Global"
    for n in sorted(names, key=len, reverse=True):
        m = re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", t)
        if m:
            pos = m.start()
            if best_pos is None or pos < best_pos or (pos == best_pos and len(n) > best_len):
                best_pos = pos
                best_len = len(n)
                best_country = _PLACES.get(n) or canonical_country(n)
    return best_country
