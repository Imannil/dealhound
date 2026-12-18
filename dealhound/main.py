from __future__ import annotations

import argparse
import logging
import random
import time
from contextlib import ExitStack

from . import craigslist
from .config import Config, load_config
from .filters import matches
from .models import Listing
from .notify import Notifier
from .store import SeenStore

log = logging.getLogger("dealhound")


def process(listings: list[Listing], cfg: Config, store: SeenStore, notifier: Notifier,
            alert: bool) -> int:
    """Alert on new, matching listings. Returns how many alerts were sent."""
    searches = {s.name: s for s in cfg.searches}
    sent = 0
    for listing in listings:
        if store.is_seen(listing.key):
            continue
        ok, why = matches(listing, searches[listing.search_name])
        if ok and alert:
            try:
                notifier.send(listing)
                sent += 1
            except Exception:
                log.exception("alert failed for %s; will retry next round", listing.url)
                continue  # don't mark seen, so it's retried
        elif not ok:
            log.debug("skip %s: %s", listing.url, why)
        store.mark(listing.key, listing.url)
    return sent


def run_once(cfg: Config, store: SeenStore, notifier: Notifier, fb=None) -> int:
    first_run = store.count() == 0
    alert = cfg.alert_on_first_run or not first_run
    if first_run and not alert:
        log.info("first run: remembering current listings without alerting")
    total = 0
    for search in cfg.searches:
        if cfg.craigslist_enabled and search.craigslist:
            try:
                total += process(craigslist.fetch(search), cfg, store, notifier, alert)
            except Exception:
                log.exception("craigslist '%s' failed", search.name)
        if fb is not None and search.facebook:
            try:
                total += process(fb.fetch(search), cfg, store, notifier, alert)
            except Exception:
                log.exception("facebook '%s' failed", search.name)
            time.sleep(random.uniform(5, 15))
    return total


def cli(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="dealhound")
    p.add_argument("command", nargs="?", default="run", choices=["run", "once", "fb-login", "urls"])
    p.add_argument("-c", "--config", default="config.yaml")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--show-browser", action="store_true", help="run Facebook with a visible window")
    args = p.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    cfg = load_config(args.config)

    if args.command == "urls":
        from . import facebook
        for s in cfg.searches:
            if s.craigslist:
                print(f"[craigslist] {s.name}: {craigslist.build_url(s)}")
            if s.facebook:
                print(f"[facebook]   {s.name}: {facebook.build_url(s)}")
        return

    if args.command == "fb-login":
        from .facebook import FacebookClient
        with FacebookClient(cfg.fb_profile, headless=False) as fb:
            fb.login_interactively()
        print("Saved. You can now set facebook_enabled: true.")
        return

    store = SeenStore(cfg.db_file)
    notifier = Notifier(cfg.notify)
    with ExitStack() as stack:
        fb = None
        if cfg.facebook_enabled and any(s.facebook for s in cfg.searches):
            from .facebook import FacebookClient
            fb = stack.enter_context(FacebookClient(cfg.fb_profile, headless=not args.show_browser))
        while True:
            sent = run_once(cfg, store, notifier, fb)
            log.info("round done: %d new alert(s)", sent)
            if args.command == "once":
                return
            wait = cfg.interval_minutes * 60 + random.uniform(0, cfg.jitter_seconds)
            log.info("next check in %.1f min", wait / 60)
            time.sleep(wait)


if __name__ == "__main__":
    cli()
