"""Download Staten Island (borough 5) ACRIS transfer documents into si_master.csv, si_legals.csv, si_parties.csv.

Staten Island deeds are recorded by the Richmond County Clerk, not ACRIS, but each transfer also files
an NYC transfer tax form (RPTT, RPTT&RET) in ACRIS with the lot, parties and amount.
Keeps the same doc types as deeds_master.csv plus RPTT and RPTT&RET.
Run from this folder: python3 fetch_staten_island.py
Every request is checked against the server's row count; the script exits non-zero on a mismatch.
"""
import csv, io, json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

TABLES = {"master": "bnx9-e6tj", "legals": "8h5j-fqxa", "parties": "636b-3b5g"}
BASE = "https://data.cityofnewyork.us/resource/"
KEEP = {"DEED", "DEEDO", "DEED RC", "DEED LE", "DEED TS", "DEEDP", "DEED COR", "CORRD", "CONDEED", "CORR LE",
        "IDED", "TODD", "RTOD", "REIT", "TORREN", "RPTT", "RPTT&RET"}
BATCH = 150
WORKERS = 8


def get(table, params, kind="csv"):
    url = f"{BASE}{TABLES[table]}.{kind}?" + urllib.parse.urlencode(params)
    for t in range(6):
        try:
            with urllib.request.urlopen(url, timeout=600) as r:
                return r.read().decode("utf-8")
        except Exception as e:
            print(f"retry {table}: {e}", flush=True)
            time.sleep(20 * (t + 1))
    raise RuntimeError(f"failed: {url[:200]}")


def count(table, where):
    return int(json.loads(get(table, {"$select": "count(*) AS n", "$where": where}, "json"))[0]["n"])


def rows(table, where):
    """All rows matching where, with the header; checked against the server count."""
    want = count(table, where)
    got = list(csv.reader(io.StringIO(get(table, {"$where": where, "$order": ":id", "$limit": want + 1}))))
    if len(got) - 1 != want:
        raise RuntimeError(f"{table}: got {len(got) - 1} rows, server says {want} for {where[:80]}")
    return got[0], got[1:]


def by_ids(table, ids):
    """Rows for a list of document_ids, fetched in parallel batches."""
    chunks = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    where = lambda c: "document_id in(" + ",".join(f"'{d}'" for d in c) + ")"
    with ThreadPoolExecutor(WORKERS) as ex:
        res = list(ex.map(lambda c: rows(table, where(c)), chunks))
    body = [r for _, b in res for r in b]
    print(f"{table}: {len(body)} rows in {len(chunks)} batches, all counts match", flush=True)
    return res[0][0], body


def write(name, header, body):
    with open(name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(body)


def main():
    header, si_legals = rows("legals", "borough='5'")
    ids = sorted({r[header.index("document_id")] for r in si_legals})
    print(f"borough 5 legals: {len(si_legals)} rows, {len(ids)} documents", flush=True)

    mh, master = by_ids("master", ids)
    types = {}
    for r in master:
        types[r[mh.index("doc_type")]] = types.get(r[mh.index("doc_type")], 0) + 1
    print("doc types:", dict(sorted(types.items(), key=lambda x: -x[1])), flush=True)
    master = [r for r in master if r[mh.index("doc_type")] in KEEP]
    keep = sorted({r[mh.index("document_id")] for r in master})
    print(f"master kept: {len(master)} rows, {len(keep)} documents; {len(ids) - len(keep)} other docs dropped")

    write("si_master.csv", mh, master)
    for t in ("legals", "parties"):  # refetch legals by id so docs that also list lots in other boroughs stay whole
        h, body = by_ids(t, keep)
        write(f"si_{t}.csv", h, body)
    print("DONE")


if __name__ == "__main__":
    main()
