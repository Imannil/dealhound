from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from dealhound import craigslist, facebook
from dealhound.config import Config, Search, load_config
from dealhound.filters import matches
from dealhound.main import run_once
from dealhound.models import Listing, parse_mileage, parse_price, parse_year
from dealhound.notify import format_message
from dealhound.store import SeenStore

FIX = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).parent.parent


def make_search(**kw):
    base = dict(
        name="s", query="honda civic", min_price=4000, max_price=12000, min_year=2012,
        max_year=2020, max_mileage=120000, title_status="clean",
        craigslist={"site": "seattle", "postal": "98101", "distance_miles": 40},
        facebook={"location": "seattle", "radius_km": 65},
    )
    base.update(kw)
    return Search(**base)


def test_parsers():
    assert parse_price("$11,500") == 11500
    assert parse_price("Free") is None
    assert parse_year("2016 Honda Civic") == 2016
    assert parse_mileage("85K miles") == 85000
    assert parse_mileage("123,456 mi") == 123456
    assert parse_mileage("Seattle, WA") is None


def test_example_config_loads():
    cfg = load_config(ROOT / "config.example.yaml")
    assert cfg.interval_minutes == 10
    assert cfg.searches[0].title_status == "clean"


def test_bad_title_status_rejected():
    with pytest.raises(ValueError):
        make_search(title_status="shiny")


def test_craigslist_url():
    q = parse_qs(urlparse(craigslist.build_url(make_search())).query)
    url = craigslist.build_url(make_search())
    assert url.startswith("https://seattle.craigslist.org/search/cto?")
    assert q["max_price"] == ["12000"]
    assert q["min_auto_year"] == ["2012"]
    assert q["max_auto_miles"] == ["120000"]
    assert q["auto_title_status"] == ["1"]
    assert q["sort"] == ["date"]
    assert q["postal"] == ["98101"]
    assert "/search/cta?" in craigslist.build_url(make_search(owner_only=False))


def test_craigslist_parse():
    rows = craigslist.parse_results((FIX / "craigslist_search.html").read_text(), "s")
    assert [r.id for r in rows] == ["7801234567", "7801234568", "tLELEK4EDQp447Sryqbou6"]
    r = rows[0]
    assert (r.price, r.year, r.mileage, r.location) == (11500, 2016, 85000, "Capitol Hill")
    new_style = rows[2]  # craigslist.org/view/d/<slug>/<id> links (late 2026 format)
    assert (new_style.price, new_style.year, new_style.mileage) == (8900, 2016, 46500)


def test_facebook_url():
    url = facebook.build_url(make_search())
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://www.facebook.com/marketplace/seattle/search?")
    assert q["maxPrice"] == ["12000"] and q["maxMileage"] == ["120000"]
    assert q["sortBy"] == ["creation_time_descend"]


def test_facebook_card():
    text = "$9,800\n2015 Toyota Corolla S\nBellevue, WA\n92K miles\n"
    l = facebook.parse_card("/marketplace/item/123456789/?ref=search", text, "s")
    assert l.url == "https://www.facebook.com/marketplace/item/123456789/"
    assert (l.price, l.title, l.location, l.year, l.mileage) == (
        9800, "2015 Toyota Corolla S", "Bellevue, WA", 2015, 92000)
    assert facebook.parse_card("/marketplace/category/vehicles", text) is None


def test_filters():
    s = make_search()
    ok = Listing("facebook", "1", "u", "2016 Civic", price=9000, year=2016, mileage=80000)
    assert matches(ok, s)[0]
    assert not matches(Listing("facebook", "2", "u", "2016 Civic rebuilt title", price=9000), s)[0]
    assert not matches(Listing("facebook", "3", "u", "x", price=20000), s)[0]
    assert not matches(Listing("facebook", "4", "u", "x", mileage=200000), s)[0]
    assert not matches(Listing("facebook", "5", "u", "2009 Civic", year=2009), s)[0]
    assert matches(Listing("facebook", "6", "u", "2016 Civic rebuilt title"),
                   make_search(title_status=None))[0]


def test_message_has_link():
    title, body = format_message(Listing("craigslist", "1", "https://x/1.html", "2016 Civic",
                                         price=9000, mileage=80000))
    assert "https://x/1.html" in body and "$9,000" in body and "80,000 mi" in body


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def send(self, l):
        self.sent.append(l)


def test_first_run_seeds_then_alerts_only_new(monkeypatch):
    html = (FIX / "craigslist_search.html").read_text()
    pages = [html, html.replace("7801234567", "7809999999")]  # one new clean listing

    def fake_fetch(search):
        return craigslist.parse_results(pages.pop(0), search.name)

    monkeypatch.setattr(craigslist, "fetch", fake_fetch)
    cfg = Config(searches=[make_search(facebook={})])
    store, n = SeenStore(":memory:"), FakeNotifier()
    assert run_once(cfg, store, n) == 0  # first run: remember, don't alert
    assert run_once(cfg, store, n) == 1  # one new clean-title listing
    assert n.sent[0].id == "7809999999"
