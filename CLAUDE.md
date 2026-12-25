# CLAUDE.md — tour_tracker

Upcoming concerts in Portland, Seattle and the SF Bay Area by artists in the
Plex music library, plus saved "trip" searches for any city and date range.
Port 3011 (compose service `tours`), tours.bix.computer behind Cloudflare
Access. Sole event source is the JamBase Data API v3, queried by metro and
matched against Plex locally, so cost tracks region event counts, not library
size.

## Commands

```bash
# Dev (outside Docker) — same URL compose uses. HTTPS only: Plex has Secure
# connections set to Required and drops plain HTTP.
set -a; . ../bix-infra/.env; set +a
export PLEX_URL=https://192-168-0-47.f36c68c9b4df46aba571b86b56ca5d01.plex.direct:32400
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest==8.3.4
.venv/bin/python -m pytest -q              # offline
.venv/bin/uvicorn main:app --reload --port 8011

# API cost per command (JamBase quota is 1,000 calls/month)
.venv/bin/python -m cli plex-sync --mbids  # 0 calls
.venv/bin/python -m cli jambase-sync       # ~31 calls (all three metros)
.venv/bin/python -m cli match              # 0
.venv/bin/python -m cli quota              # free; exits 1 if JamBase is charging
.venv/bin/python -m cli trip add "Boston, MA" 2026-11-10 2026-11-15  # ~3
.venv/bin/python -m cli trip update <id>   # ~2

# Production — pytest gates the Docker build
cd /home/matt/apps/bix-infra && docker compose build tours && docker compose up -d tours
```

## Cron (host crontab, logs to `bix-infra/logs/tours/cron.log`)

`plex-sync` daily 06:10, `quota` 06:15, `jambase-sync` **every two days** 06:20
(`*/2`: at most 16 runs ≈ 500 calls/month against the 1,000 quota), `match`
06:30, digests Mon 06:40 (`new`) and Thu 06:40 (`portland`). 06:xx because
03:50–05:10 is congested by the log dump, the 04:00 recreate, rage jobs and
log review.

## Gotchas

- **Plex section 4 "Audiobooks" is also `type=artist`**; only section 3 is scanned.
- **`jambase:53` "Portland Area" is Portland, MAINE.** `events.assert_metro_regions`
  refuses to sync if metro 17 stops reporting `US-OR`.
- **JamBase JSON-LD is inconsistent:** region is an ISO string, a full name or
  an object depending on level; `geo` uses `@type` or `type`; empty is `""`
  not `null`; metro ids arrive as bare ints but config uses `jambase:4`. Use
  the `events` coercion helpers (without `canon_metro` the Portland-preferred
  rule silently never fires).
- **`startDate` is venue-local with no offset.** Never convert it.
- **No MBID matching:** JamBase never returns MusicBrainz ids. Plex MBIDs are
  stored anyway in case a tier ever exposes them.
- **No genre gating:** Plex and JamBase genre vocabularies don't overlap;
  gating sent 131 of 144 correct matches to review. Genres are evidence only.
- **`ticketingLinkSecondary` is resale.** Only `ticketingLinkPrimary` is the seller.
- **The Developer plan bills overage instead of blocking**, and charging shows
  only in `GET /v3/quota` (free to call). The budget guard is what stops
  charges: it refuses a sync up front if the last sync's call count won't fit
  (no half-pulls), and any charging reading logs `JAMBASE CHARGING` at ERROR,
  shows a "!" banner, and blocks all API calls until a clean reading.
- **30-day retention (Developer terms §4):** `events.prune` enforces it after
  every sync, including digest files. Trial-era data was wiped on moving to
  Developer (2026-10-05); trial terms require deleting cached data at expiry.
- **Full pulls only;** events absent from a pull get `removed_at`.
- **Trip searches never write the west-coast tables** (`event`, `artist_link`):
  doing so would put them on the main page and digests, and the next sync
  would mark them removed. They share the monthly quota with the sync.
- **Digests are written once, never recomputed:** rss_feed's guids derive from
  kind + date, so changing content behind a guid makes readers re-show items.
  Bodies are HTML in RSS descriptions, so every name is `html.escape`d.
- **Trip cities come from `cities.tsv`** (GeoNames, US/CA/AU, regenerate with
  `build_cities.py`; don't hand-edit). An unknown or ambiguous city is refused
  before any JamBase call, and the state/province always goes to JamBase.
- **Festivals match many artists:** `render.collect` groups by event.
- **No tour names:** JamBase has no such field; setlist.fm was declined.
