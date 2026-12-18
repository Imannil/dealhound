"""Client-side checks applied after each site's own search filters.

The sites already filter most things server-side, but results can leak
through (promoted listings, sellers who type the wrong year, etc.), and
Facebook search can't filter on title status at all. These checks only
reject a listing when the data is present and clearly out of range.
"""
from __future__ import annotations

from .config import Search
from .models import Listing

BAD_TITLE_WORDS = ("salvage", "rebuilt", "rebuild", "branded title", "flood", "parts only", "lemon")


def matches(listing: Listing, search: Search) -> tuple[bool, str]:
    if listing.price is not None:
        if search.min_price is not None and listing.price < search.min_price:
            return False, "price below min"
        if search.max_price is not None and listing.price > search.max_price:
            return False, "price above max"
    if listing.year is not None:
        if search.min_year is not None and listing.year < search.min_year:
            return False, "year below min"
        if search.max_year is not None and listing.year > search.max_year:
            return False, "year above max"
    if listing.mileage is not None and search.max_mileage is not None:
        if listing.mileage > search.max_mileage:
            return False, "mileage above max"

    text = f"{listing.title} {listing.extra.get('description', '')}".lower()
    if search.title_status == "clean" and any(w in text for w in BAD_TITLE_WORDS):
        return False, "listing mentions a branded title"
    for word in search.exclude_keywords:
        if word.lower() in text:
            return False, f"excluded keyword '{word}'"
    return True, ""
