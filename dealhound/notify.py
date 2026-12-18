"""Send an alert to your phone. Secrets come from environment variables.

- ntfy (easiest): install the free ntfy app, subscribe to a long random topic
  name, set notify.method: ntfy and notify.topic in config.yaml.
- telegram: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
- console: just prints (for testing).
"""
from __future__ import annotations

import logging
import os

import requests

from .models import Listing

log = logging.getLogger(__name__)


def format_message(listing: Listing) -> tuple[str, str]:
    bits = []
    if listing.price is not None:
        bits.append(f"${listing.price:,}")
    if listing.year:
        bits.append(str(listing.year))
    if listing.mileage is not None:
        bits.append(f"{listing.mileage:,} mi")
    if listing.location:
        bits.append(listing.location)
    title = f"[{listing.source}] {listing.title}"[:250]
    body = " · ".join(bits) + f"\n{listing.url}"
    return title, body


class Notifier:
    def __init__(self, settings: dict):
        self.method = settings.get("method", "console")
        self.settings = settings

    def send(self, listing: Listing) -> None:
        title, body = format_message(listing)
        if self.method == "ntfy":
            server = self.settings.get("server", "https://ntfy.sh").rstrip("/")
            topic = self.settings.get("topic") or os.environ.get("NTFY_TOPIC")
            if not topic:
                raise ValueError("ntfy needs notify.topic in config or NTFY_TOPIC env var")
            r = requests.post(
                f"{server}/{topic}",
                data=body.encode(),
                headers={
                    "Title": title.encode("utf-8"),
                    "Click": listing.url,
                    "Priority": "high",
                    "Tags": "car",
                },
                timeout=15,
            )
            r.raise_for_status()
        elif self.method == "telegram":
            token = os.environ["TELEGRAM_BOT_TOKEN"]
            chat_id = os.environ["TELEGRAM_CHAT_ID"]
            r = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": f"{title}\n{body}"},
                timeout=15,
            )
            r.raise_for_status()
        else:
            print(f"\n🚗 {title}\n   {body}\n", flush=True)
