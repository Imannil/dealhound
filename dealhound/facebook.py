"""Facebook Marketplace vehicles search, driven through a real browser.

Heads up: Meta's terms prohibit automated collection, and Facebook may
challenge or restrict accounts that look automated. Keep the interval
modest (10+ minutes), run it from your own computer, and use at your own
risk. Facebook is OFF by default (facebook_enabled: false).

Your password is never stored here. Run `dealhound fb-login` once; it opens a
browser window where you log in yourself, and the session cookie is kept in
facebook_profile_dir.

Facebook search can't filter on title status, so filters.py drops listings
whose title mentions salvage/rebuilt. Open the listing to double-check.
"""
from __future__ import annotations

import logging
import random
import re
from pathlib import Path
from urllib.parse import urlencode

from .config import Search
from .models import Listing, parse_mileage, parse_price, parse_year

log = logging.getLogger(__name__)

_ITEM_RE = re.compile(r"/marketplace/item/(\d+)")


def build_url(search: Search) -> str:
    fb = search.facebook
    location = fb.get("location")
    if not location:
        raise ValueError(
            f"search '{search.name}': facebook.location is required "
            "(the city slug from your Marketplace URL, e.g. 'seattle' or 'la')"
        )
    params: dict = {
        "sortBy": "creation_time_descend",
        "exact": "false",
        "topLevelVehicleType": "car_truck",
    }
    if search.query:
        params["query"] = search.query
    if search.min_price is not None:
        params["minPrice"] = search.min_price
    if search.max_price is not None:
        params["maxPrice"] = search.max_price
    if search.min_year is not None:
        params["minYear"] = search.min_year
    if search.max_year is not None:
        params["maxYear"] = search.max_year
    if search.max_mileage is not None:
        params["maxMileage"] = search.max_mileage
    if fb.get("radius_km"):
        params["radius"] = fb["radius_km"]
    path = "search" if search.query else "vehicles"
    return f"https://www.facebook.com/marketplace/{location}/{path}?{urlencode(params)}"


def parse_card(href: str, text: str, search_name: str = "") -> Listing | None:
    """Turn one result card (its link + visible text) into a Listing.

    A card's text is usually lines like:
        $12,500
        2016 Honda Civic LX
        Seattle, WA
        85K miles
    """
    m = _ITEM_RE.search(href)
    if not m:
        return None
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    price = None
    title = ""
    location = ""
    mileage = None
    for ln in lines:
        if price is None and ln.startswith("$"):
            price = parse_price(ln)
        elif mileage is None and parse_mileage(ln) is not None and "mile" in ln.lower():
            mileage = parse_mileage(ln)
        elif not title and not ln.startswith("$"):
            title = ln
        elif title and not location and not ln.startswith("$"):
            location = ln
    item_id = m.group(1)
    return Listing(
        source="facebook",
        id=item_id,
        url=f"https://www.facebook.com/marketplace/item/{item_id}/",
        title=title,
        price=price,
        location=location,
        year=parse_year(title),
        mileage=mileage,
        search_name=search_name,
    )


class FacebookClient:
    def __init__(self, profile_dir: Path, headless: bool = True):
        self.profile_dir = profile_dir
        self.headless = headless
        self._pw = None
        self._ctx = None

    def __enter__(self) -> "FacebookClient":
        from playwright.sync_api import sync_playwright

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            str(self.profile_dir), headless=self.headless, viewport={"width": 1280, "height": 900}
        )
        return self

    def __exit__(self, *exc) -> None:
        if self._ctx:
            self._ctx.close()
        if self._pw:
            self._pw.stop()

    def login_interactively(self) -> None:
        page = self._ctx.new_page()
        page.goto("https://www.facebook.com/login")
        input("Log in to Facebook in the browser window, then press Enter here... ")
        page.close()

    def fetch(self, search: Search) -> list[Listing]:
        page = self._ctx.new_page()
        try:
            page.goto(build_url(search), wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(random.randint(3000, 6000))
            if "/login" in page.url or "checkpoint" in page.url:
                raise RuntimeError(
                    "Facebook wants you to log in or verify. Run `dealhound fb-login`."
                )
            page.mouse.wheel(0, 2500)
            page.wait_for_timeout(random.randint(1500, 3000))
            cards = page.eval_on_selector_all(
                'a[href*="/marketplace/item/"]',
                "els => els.map(e => ({href: e.getAttribute('href'), text: e.innerText}))",
            )
        finally:
            page.close()
        seen: set[str] = set()
        out: list[Listing] = []
        for c in cards:
            listing = parse_card(c["href"] or "", c["text"] or "", search.name)
            if listing and listing.id not in seen:
                seen.add(listing.id)
                out.append(listing)
        log.info("facebook '%s': %d results", search.name, len(out))
        return out
