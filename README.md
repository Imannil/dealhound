# dealhound

Watches Craigslist and Facebook Marketplace for used cars that match your
filters (price, make/model, year, mileage, title status) and sends the
listing link to your phone, so you can message the seller first.

## How it works

Every 10 minutes (configurable) dealhound:

1. Runs each of your saved searches on Craigslist (and Facebook, if enabled).
2. Skips anything it has already seen (stored in a small SQLite file).
3. Double-checks price, year, mileage and title status, and drops listings
   that mention "salvage", "rebuilt", etc. when you want a clean title.
4. Sends you a push notification with the price, year, mileage and link.

The first run only remembers what's already listed, so you don't get flooded.

## Setup (Mac)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[facebook,dev]'
python -m playwright install chromium   # only needed for Facebook

cp config.example.yaml config.yaml      # then edit your searches
dealhound urls                          # print the search URLs; open them to sanity-check
dealhound once                          # one round, then exit
dealhound                               # keep running, checking every interval_minutes
```

### Phone alerts

Easiest is **ntfy** (free): install the ntfy app on your phone, subscribe to a
long random topic name (anyone who knows the name can read it), and put the same
name under `notify.topic`. Tapping the alert opens the listing.

Telegram also works: set `notify.method: telegram` and the
`TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` environment variables.

### Facebook Marketplace

Facebook needs you to be logged in, so run this once and log in yourself in
the window that opens. Your password is never stored, only the browser session:

```bash
dealhound fb-login
```

Then set `facebook_enabled: true`.

**Risks:** Meta's terms prohibit automated data collection, and Facebook can
show CAPTCHAs or restrict accounts that look automated. dealhound uses a real
browser, a randomized interval and a handful of page loads per round to stay
gentle, but the risk is yours. If Facebook asks you to verify, the bot logs
an error; run `dealhound fb-login` again.

Facebook search can't filter by title status, so dealhound filters on the
listing title only. Confirm the title with the seller.

## Keeping it running

It has to run on a computer that stays on. Simple options:

- Leave a terminal open running `dealhound`.
- Use `caffeinate -i dealhound` on a Mac so it doesn't sleep.
- Later: a launchd job or a small always-on box (Raspberry Pi, old laptop).

## Tests

```bash
pytest
```
