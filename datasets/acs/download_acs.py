import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from fetch import read_key

VARS = {
    "B01003_001E": "pop",
    "B19013_001E": "med_income",
    "B25064_001E": "med_rent",
    "B25077_001E": "med_value",
    "B25035_001E": "med_year_built",
    "B25002_001E": "units",
    "B25002_003E": "vacant",
    "B25003_001E": "occupied",
    "B25003_002E": "owner_occ",
    "B23025_003E": "civ_lf",
    "B23025_005E": "unemployed",
    "B15003_001E": "pop25",
    "B15003_022E": "bachelors",
    "B15003_023E": "masters",
    "B15003_024E": "prof_deg",
    "B15003_025E": "doctorate",
    "B25071_001E": "rent_burden_med",
}
HH_VARS = {
    "B11001_001E": "households",
    "B11001_002E": "family_hh",
    "B11001_008E": "alone_hh",
    "B11001_009E": "nonfam_not_alone",
    "B11005_002E": "hh_with_kids",
    "B25010_001E": "avg_hh_size",
    "B25010_002E": "avg_hh_size_own",
    "B25010_003E": "avg_hh_size_rent",
    "B01003_001E": "pop",
    "B01002_001E": "median_age",
}
SETS = {"acs5": VARS, "acs5hh": HH_VARS}
STATES = ["01", "02", "04", "05", "06", "08", "09", "10", "11", "12", "13", "15", "16", "17", "18", "19", "20",
          "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37",
          "38", "39", "40", "41", "42", "44", "45", "46", "47", "48", "49", "50", "51", "53", "54", "55", "56"]


def key():
    return read_key("CENSUS_API_KEY")


MISSING = {}


def get(year, geo_for, geo_in=None, tries=4, vars_=VARS):
    err = "?"
    i = 0
    while i < tries:
        vs = [v for v in vars_ if v not in MISSING.get(year, set())]
        params = {"get": ",".join(vs), "for": geo_for, "key": key()}
        if geo_in:
            params["in"] = geo_in
        url = f"https://api.census.gov/data/{year}/acs/acs5?" + urllib.parse.urlencode(params)
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if "unknown variable" in body:
                v = body.split("'")[1]
                MISSING.setdefault(year, set()).add(v)
                print(f"  {year}: {v} not available, skipping it", flush=True)
                continue
            err = f"HTTP {e.code}: {body[:200]}"
        except Exception as e:
            err = type(e).__name__
        i += 1
        time.sleep(5 * i)
    raise RuntimeError(f"ACS {year} {geo_for} {geo_in}: failed ({err})")


def write(rows, path, vars_=VARS):
    import csv
    hdr = [vars_.get(c, c) for c in rows[0]]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(hdr)
        w.writerows(rows[1:])


def main(sets=("acs5", "acs5hh")):
    OUT.mkdir(parents=True, exist_ok=True)
    for pre in sets:
        V = SETS[pre]
        MISSING.clear()
        for y in range(2009, 2025):
            p = OUT / f"{pre}_county_{y}.csv"
            if not p.exists():
                write(get(y, "county:*", vars_=V), p, V)
                print(pre, "county", y, flush=True)
        for y in range(2011, 2025):
            p = OUT / f"{pre}_zcta_{y}.csv"
            if p.exists():
                continue
            if y >= 2020:
                rows = get(y, "zip code tabulation area:*", vars_=V)
            else:
                rows = None
                for st in STATES:
                    r = get(y, "zip code tabulation area:*", f"state:{st}", vars_=V)
                    rows = r if rows is None else rows + r[1:]
            write(rows, p, V)
            print(pre, "zcta", y, len(rows) - 1, flush=True)


if __name__ == "__main__":
    main()
