"""Craigslist cars+trucks search.

Craigslist does the heavy filtering server-side through URL parameters, and
its search page ships a plain-HTML list of results (li.cl-static-search-result)
that we parse. No login needed.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

from .config import Search
from .models import Listing, parse_mileage, parse_price, parse_year

log = logging.getLogger(__name__)

# Craigslist's auto_title_status codes.
TITLE_CODES = {"clean": 1, "salvage": 2, "rebuilt": 3, "parts": 4, "lien": 5, "missing": 6}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# Old links end in /1234567890.html; since late 2026 they look like
# https://www.craigslist.org/view/d/<slug>/<alphanumeric id>.
_ID_RE = re.compile(r"/(\d{8,})\.html|/view/d/[^/]+/([A-Za-z0-9]+)/?(?:[?#]|$)")


def build_url(search: Search) -> str:
    cl = search.craigslist
    site = cl.get("site")
    if not site:
        raise ValueError(f"search '{search.name}': craigslist.site is required (e.g. 'sfbay')")
    category = "cto" if search.owner_only else "cta"  # cto = by owner only
    params: dict = {"sort": "date"}
    if search.query:
        params["query"] = search.query
    if search.min_price is not None:
        params["min_price"] = search.min_price
    if search.max_price is not None:
        params["max_price"] = search.max_price
    if search.min_year is not None:
        params["min_auto_year"] = search.min_year
    if search.max_year is not None:
        params["max_auto_year"] = search.max_year
    if search.max_mileage is not None:
        params["max_auto_miles"] = search.max_mileage
    if search.title_status:
        params["auto_title_status"] = TITLE_CODES[search.title_status]
    if cl.get("postal"):
        params["postal"] = cl["postal"]
        params["search_distance"] = cl.get("distance_miles", 50)
    return f"https://{site}.craigslist.org/search/{category}?{urlencode(params)}"


def parse_results(html: str, search_name: str = "") -> list[Listing]:
    soup = BeautifulSoup(html, "html.parser")
    out: list[Listing] = []
    for li in soup.select("li.cl-static-search-result"):
        a = li.find("a", href=True)
        if not a:
            continue
        url = a["href"]
        m = _ID_RE.search(url)
        if not m:
            continue
        listing_id = m.group(1) or m.group(2)
        title_el = li.select_one(".title")
        title = (title_el.get_text(strip=True) if title_el else li.get("title", "")).strip()
        price_el = li.select_one(".price")
        loc_el = li.select_one(".location")
        out.append(
            Listing(
                source="craigslist",
                id=listing_id,
                url=url,
                title=title,
                price=parse_price(price_el.get_text() if price_el else ""),
                location=loc_el.get_text(strip=True) if loc_el else "",
                year=parse_year(title),
                mileage=parse_mileage(title),
                search_name=search_name,
            )
        )
    return out


def fetch(search: Search, session: requests.Session | None = None) -> list[Listing]:
    url = build_url(search)
    s = session or requests.Session()
    r = s.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    listings = parse_results(r.text, search.name)
    log.info("craigslist '%s': %d results", search.name, len(listings))
    return listings
