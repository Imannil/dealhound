from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

TITLE_STATUSES = ("clean", "salvage", "rebuilt", "parts", "lien", "missing")


@dataclass
class Search:
    name: str
    query: str = ""  # free text, e.g. "honda civic"
    min_price: int | None = None
    max_price: int | None = None
    min_year: int | None = None
    max_year: int | None = None
    max_mileage: int | None = None
    title_status: str | None = "clean"  # one of TITLE_STATUSES, or None for any
    owner_only: bool = True  # skip dealers where the site supports it
    exclude_keywords: list[str] = field(default_factory=list)
    craigslist: dict = field(default_factory=dict)  # {site, postal, distance_miles}
    facebook: dict = field(default_factory=dict)  # {location, radius_km}

    def __post_init__(self) -> None:
        if self.title_status and self.title_status not in TITLE_STATUSES:
            raise ValueError(
                f"search '{self.name}': title_status must be one of {TITLE_STATUSES} or null"
            )


@dataclass
class Config:
    searches: list[Search]
    interval_minutes: float = 10
    jitter_seconds: int = 60
    alert_on_first_run: bool = False
    notify: dict = field(default_factory=lambda: {"method": "console"})
    db_path: str = "~/.dealhound/seen.db"
    facebook_profile_dir: str = "~/.dealhound/fb-profile"
    facebook_enabled: bool = False
    craigslist_enabled: bool = True

    @property
    def db_file(self) -> Path:
        return Path(self.db_path).expanduser()

    @property
    def fb_profile(self) -> Path:
        return Path(self.facebook_profile_dir).expanduser()


def load_config(path: str | Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text()) or {}
    searches = [Search(**s) for s in raw.pop("searches", [])]
    if not searches:
        raise ValueError("config has no searches")
    return Config(searches=searches, **raw)
