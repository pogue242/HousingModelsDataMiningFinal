"""Pull NYC (5 boroughs) sold + active listings from Realtor.com via HomeHarvest.

Resumable: each chunk is saved to raw/ and skipped on rerun. Run `python pull_nyc.py combine`
at the end to write nyc_listings.csv and nyc_listings_cleaned.csv. Log lines go to stdout (BLOCKED / DONE / ERROR are greppable).
"""
import random
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from homeharvest import AuthenticationError, NetworkError, RateLimitError, scrape_property
from homeharvest.core.scrapers.models import Property
from pydantic import ValidationError

# homeharvest 2.1.0 types hoa_fee as int but the API returns decimals (e.g. 3594.14), which crashes the parse
Property.model_fields["hoa_fee"].annotation = float | None
Property.model_rebuild(force=True)

# Realtor.com county name -> borough
COUNTIES = {"New York": "Manhattan", "Kings": "Brooklyn", "Queens": "Queens", "Bronx": "Bronx", "Richmond": "Staten Island"}
START, END = date(2017, 1, 1), date(2026, 12, 31)  # sold search returned nothing for 2003-2016 in testing
KEEP = [  # join keys + model features only; agent/photo/open-house columns dropped
    "property_id", "listing_id", "status", "mls_status", "formatted_address", "full_street_line", "street", "unit",
    "city", "zip_code", "county", "fips_code", "latitude", "longitude", "neighborhoods",
    "style", "beds", "full_baths", "half_baths", "sqft", "lot_sqft", "year_built", "stories", "parking_garage",
    "new_construction", "hoa_fee", "list_price", "original_list_price", "list_date", "pending_date",
    "sold_price", "last_sold_date", "last_sold_price", "days_on_mls", "price_per_sqft",
    "assessed_value", "estimated_value", "tax",
]
RAW = Path(__file__).parent / "raw"
DELAY = 6  # seconds between requests (+ jitter); no published limit, so stay well under a request every few seconds


def months(start, end):
    d = start
    while d <= end:
        nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        yield d, min(nxt - timedelta(days=1), end)
        d = nxt


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def fetch(county, listing_type, d0=None, d1=None):
    """One query with backoff on blocks. Splits the date range if it hits the 10k cap."""
    wait = 300
    while True:
        try:
            kw = dict(date_from=d0.isoformat(), date_to=d1.isoformat()) if d0 else {}
            df = scrape_property(location=f"{county} County, NY", listing_type=listing_type,
                                 extra_property_data=False, parallel=False, **kw)
            break
        except (AuthenticationError, RateLimitError) as e:
            log(f"BLOCKED {county} {listing_type} {d0}: {type(e).__name__}; sleeping {wait // 60} min")
            time.sleep(wait)
            wait = min(wait * 2, 3600)
        except NetworkError as e:
            log(f"NETWORK {county} {listing_type} {d0}: {e}; retry in 60s")
            time.sleep(60)
    time.sleep(DELAY + random.uniform(0, 3))
    if len(df) >= 10_000 and d0 and d0 < d1:
        mid = d0 + (d1 - d0) // 2
        log(f"SPLIT {county} {d0}..{d1} hit 10k cap")
        return pd.concat([fetch(county, listing_type, d0, mid), fetch(county, listing_type, mid + timedelta(days=1), d1)])
    return df


def save(df, path, county):
    df = df.reindex(columns=KEEP)
    df = df[df["county"] == county]  # county search can bleed into neighbors (e.g. Nassau)
    df.to_csv(path, index=False)
    return len(df)


def pull():
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = [(c, t, None, None) for t in ("for_sale", "pending") for c in COUNTIES]
    jobs += [(c, "sold", d0, d1) for d0, d1 in months(START, min(END, date.today())) for c in COUNTIES]
    total = 0
    for i, (county, ltype, d0, d1) in enumerate(jobs, 1):
        path = RAW / f"{ltype}_{county.replace(' ', '')}_{d0.strftime('%Y-%m') if d0 else 'current'}.csv"
        if path.exists():
            continue
        try:
            df = fetch(county, ltype, d0, d1)
        except ValidationError as e:  # not saved, so a rerun retries this chunk
            log(f"ERROR parse {path.name}: {str(e).splitlines()[1:3]}")
            continue
        n = save(df, path, county)
        total += n
        log(f"OK {i}/{len(jobs)} {path.name} rows={n} session_total={total}")
    log("DONE all chunks pulled")


def combine():
    df = pd.concat([pd.read_csv(p) for p in sorted(RAW.glob("*.csv")) if p.stat().st_size > 0], ignore_index=True)
    df.insert(0, "borough", df["county"].map(COUNTIES))
    df = df.drop_duplicates(subset=["property_id", "status", "last_sold_date", "list_date"])
    out = RAW.parent / "nyc_listings.csv"  # original, uncleaned combine
    df.to_csv(out, index=False)
    log(f"combined {len(df)} rows -> {out}")
    # cleaning steps
    # one row per property: keep the version with the latest list/pending/sold date
    recent = df[["list_date", "pending_date", "last_sold_date"]].apply(pd.to_datetime, errors="coerce").max(axis=1)
    df = df.assign(_recent=recent).sort_values("_recent", kind="stable").drop_duplicates("property_id", keep="last").drop(columns="_recent")
    assert df["property_id"].is_unique
    leakage = ["last_sold_price", "price_per_sqft", "list_price", "estimated_value"]  # derived from / proxies for sale price
    empty = ["assessed_value", "tax", "original_list_price"]  # need extra_property_data, which is blocked
    df = df.drop(columns=leakage + empty)
    out = RAW.parent / "nyc_listings_cleaned.csv"
    df.to_csv(out, index=False)
    log(f"cleaned {len(df)} rows -> {out}")


m = list(months(date(2024, 11, 15), date(2025, 2, 10)))
assert m == [(date(2024, 11, 15), date(2024, 11, 30)), (date(2024, 12, 1), date(2024, 12, 31)),
             (date(2025, 1, 1), date(2025, 1, 31)), (date(2025, 2, 1), date(2025, 2, 10))], m

if __name__ == "__main__":
    combine() if sys.argv[1:] == ["combine"] else pull()
