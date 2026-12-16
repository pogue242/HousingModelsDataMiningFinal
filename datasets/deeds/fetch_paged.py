"""Download the full ACRIS Legals and Parties tables from the NYC Open Data API in parallel pages.

Run from this folder: python3 fetch_paged.py
Each document_id range is paged by key (document_id), written to raw/<table>/<range>.csv,
and its row count is checked against the server's count for that range.
"""
import csv, io, json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TABLES = {"legals": "8h5j-fqxa", "parties": "636b-3b5g"}
BASE = "https://data.cityofnewyork.us/resource/"
LIMIT = 200_000
WORKERS = 6
# Cut points over the document_id string space: numeric ACRIS ids by year, then the BK_/FT_ ids.
CUTS = ["0"] + [str(y) for y in range(2003, 2028)] + ["A", "FT_2", "FT_3", "FT_4", "ZZZZ"]  # the server collation sorts "~" low, so the end is ZZZZ


def get(table, params, kind="csv"):
    url = f"{BASE}{TABLES[table]}.{kind}?" + urllib.parse.urlencode(params)
    for t in range(6):
        try:
            with urllib.request.urlopen(url, timeout=900) as r:
                return r.read().decode("utf-8")
        except Exception as e:
            print(f"retry {table} {params.get('$where')}: {e}", flush=True)
            time.sleep(30 * (t + 1))
    raise RuntimeError(f"failed: {url}")


def fetch_range(table, lo, hi):
    out = Path(f"raw/{table}/{lo}_{hi}.csv")
    where_range = f"document_id >= '{lo}' AND document_id < '{hi}'"
    want = int(json.loads(get(table, {"$select": "count(*) AS n", "$where": where_range}, "json"))[0]["n"])
    n, start, header = 0, lo, None
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        while True:
            rows = list(csv.reader(io.StringIO(get(table, {
                "$where": f"document_id >= '{start}' AND document_id < '{hi}'",
                "$order": "document_id", "$limit": LIMIT}))))
            if header is None:
                header = rows[0]
                w.writerow(header)
                i = header.index("document_id")
            body = rows[1:]
            if len(body) < LIMIT:  # last page of this range
                w.writerows(body)
                n += len(body)
                break
            # A document's rows may straddle the page edge: drop the last document and start the next page at it.
            last = body[-1][i]
            keep = [r for r in body if r[i] != last]
            if not keep:
                raise RuntimeError(f"one document has over {LIMIT} rows: {last}")
            w.writerows(keep)
            n += len(keep)
            start = last
    status = "ok" if n == want else f"MISMATCH (server {want})"
    print(f"{table} {lo}..{hi}: {n} rows {status}", flush=True)
    return n if n == want else -1


def main():
    jobs = [(t, lo, hi) for t in TABLES for lo, hi in zip(CUTS, CUTS[1:])]
    for t in TABLES:
        Path(f"raw/{t}").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as ex:
        got = list(ex.map(lambda j: fetch_range(*j), jobs))
    ok = -1 not in got
    for t in TABLES:  # the ranges must also cover the whole table
        total = int(json.loads(get(t, {"$select": "count(*) AS n"}, "json"))[0]["n"])
        n = sum(g for j, g in zip(jobs, got) if j[0] == t)
        print(f"{t}: {n} of {total} rows")
        ok = ok and n == total
    print("all ranges match" if ok else "MISMATCH")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
