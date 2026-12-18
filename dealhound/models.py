from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Listing:
    source: str  # "craigslist" or "facebook"
    id: str
    url: str
    title: str
    price: int | None = None
    location: str = ""
    year: int | None = None
    mileage: int | None = None
    search_name: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"


_PRICE_RE = re.compile(r"\$\s?([\d,]+)")
_YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
_MILES_RE = re.compile(r"([\d.,]+)\s*(k|K)?\s*(?:mi\b|miles\b)", re.IGNORECASE)


def parse_price(text: str) -> int | None:
    m = _PRICE_RE.search(text or "")
    return int(m.group(1).replace(",", "")) if m else None


def parse_year(text: str) -> int | None:
    m = _YEAR_RE.search(text or "")
    return int(m.group(1)) if m else None


def parse_mileage(text: str) -> int | None:
    """'85K miles' -> 85000, '123,456 mi' -> 123456."""
    m = _MILES_RE.search(text or "")
    if not m:
        return None
    num = float(m.group(1).replace(",", ""))
    if m.group(2):
        num *= 1000
    return int(num)
