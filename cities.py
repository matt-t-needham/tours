"""City index for the trip form: autocomplete and an up-front existence check.

cities.tsv is built from GeoNames (CC BY 4.0) by build_cities.py and covers
the US, Canada and Australia, so suggestions and validation cost no JamBase
calls; an unknown or ambiguous city is refused before any quota is spent.

Labels are "Portland, OR" in the US and "Perth, WA, Australia" elsewhere:
WA and NT are each both a US/Canadian and an Australian code.
"""
import re
import unicodedata
from functools import lru_cache
from typing import NamedTuple

import config

SOURCE = config.BASE_DIR / "cities.tsv"
COUNTRY_NAMES = {"CA": "Canada", "AU": "Australia"}

# Abbreviations people type for the words GeoNames spells out.
_ABBREV = {"st": "saint", "ste": "sainte", "ft": "fort", "mt": "mount"}


class City(NamedTuple):
    key: str        # normalised name, for matching
    name: str
    country: str    # ISO 3166-1 alpha-2
    region: str     # state/province/territory, ISO 3166-2 without the country
    population: int

    @property
    def label(self) -> str:
        return f"{self.name}, {self.qualifier}"

    @property
    def qualifier(self) -> str:
        """What follows the name in the label: 'OR', or 'WA, Australia'."""
        if self.country == "US":
            return self.region
        return f"{self.region}, {COUNTRY_NAMES[self.country]}"

    @property
    def state_iso(self) -> str:
        """JamBase's geoStateIso: 'US-OR', 'CA-ON', 'AU-NSW'."""
        return f"{self.country}-{self.region}"


class UnknownCity(ValueError):
    pass


def normalise(text: str) -> str:
    """'St. Louis' -> 'saint louis'; 'Montréal' -> 'montreal'."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    words = re.sub(r"[.\-']", " ", text).split()
    return " ".join(_ABBREV.get(w, w) for w in words)


def _tail(text: str) -> str:
    """Normalised qualifier for comparison: ' wa ,australia ' -> 'wa, australia'."""
    return ", ".join(p for p in (" ".join(s.split()).casefold() for s in text.split(",")) if p)


@lru_cache(maxsize=1)
def _index() -> tuple[list[City], dict[str, list[City]]]:
    """Every city, most populous first, plus a by-name lookup."""
    cities: list[City] = []
    with open(SOURCE, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            name, country, region, pop = line.rstrip("\n").split("\t")
            cities.append(City(normalise(name), name, country, region, int(pop)))
    by_name: dict[str, list[City]] = {}
    for c in cities:
        by_name.setdefault(c.key, []).append(c)
    return cities, by_name


def _split(query: str) -> tuple[str, str]:
    """'Perth, wa, aus' -> ('perth', 'wa, aus'): the name, and the qualifier typed so far."""
    name, _, rest = (query or "").partition(",")
    return normalise(name), _tail(rest)


def suggest(query: str, limit: int = 8) -> list[str]:
    """Labels of cities whose name starts with the query, exact names first,
    then by population. Anything after a comma narrows by the label's
    qualifier ('portland, m' -> Portland, ME; 'perth, wa, a' -> Australia)."""
    name, rest = _split(query)
    if not name:
        return []
    cities, _ = _index()
    hits = [c for c in cities
            if c.key.startswith(name) and _tail(c.qualifier).startswith(rest)]
    hits.sort(key=lambda c: c.key != name)   # stable: population order kept within
    return [c.label for c in hits[:limit]]


def lookup(query: str) -> City:
    """The one city a query names. Raises UnknownCity for a city that isn't in
    the index, or a query that fits several ('Portland', 'Perth, WA')."""
    name, rest = _split(query)
    if not name:
        raise UnknownCity("enter a city, e.g. 'Boston, MA'")
    shown = " ".join(query.split(",")[0].split())
    _, by_name = _index()
    matches = by_name.get(name, [])
    if not matches:
        raise UnknownCity(f"no city called {shown!r} — pick one from the suggestions")
    if rest:
        hits = [c for c in matches
                if _tail(c.qualifier) == rest or c.region.casefold() == rest]
    else:
        hits = matches
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise UnknownCity(f"no {shown} there — try {', '.join(c.label for c in matches[:3])}")
    raise UnknownCity(f"{len(hits)} places are called {shown} — pick one, "
                      f"e.g. {', '.join(c.label for c in hits[:3])}")
