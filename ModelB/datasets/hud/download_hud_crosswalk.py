import argparse
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from fetch import read_key

URL = "https://www.huduser.gov/hudapi/public/usps"


def token():
    return read_key("HUD_TOKEN")


def fetch(year, quarter):
    req = urllib.request.Request(f"{URL}?type=7&query=All&year={year}&quarter={quarter}",
                                 headers={"Authorization": f"Bearer {token()}", "User-Agent": "housing-research"})
    with urllib.request.urlopen(req, timeout=300) as r:
        js = json.load(r)
    data = js["data"] if isinstance(js, dict) else js[0]["data"]
    return pd.DataFrame(data["results"] if isinstance(data, dict) else data[0]["results"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--quarter", type=int, default=2)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    df = fetch(a.year, a.quarter)
    df = df.rename(columns={"county": "fips", "geoid": "zip"})
    f = OUT / f"county_zip_{a.year}q{a.quarter}.csv"
    df.to_csv(f, index=False)
    print(f"{len(df):,} county-zip rows, columns {list(df.columns)} -> {f.name}")


if __name__ == "__main__":
    main()
