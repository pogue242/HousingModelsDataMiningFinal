"""Filter the full ACRIS Legals and Parties downloads in raw/<table>/*.csv (from fetch_paged.py) to the deeds in deeds_master.csv.

deeds_master.csv comes straight from the API, already limited to deed types recorded from 2002 on:
DEED, DEEDO, DEED RC/LE/TS, DEEDP, DEED COR, CORRD, CONDEED, CORR LE, IDED, TODD, RTOD, REIT, TORREN.
Run from this folder: python3 filter_deeds.py
Writes deeds_legals.csv, deeds_parties.csv (all text, rows unchanged).
"""
import glob

import pandas as pd


def main():
    ids = set(pd.read_csv("deeds_master.csv", dtype=str, usecols=["document_id"])["document_id"])
    print("master", len(ids))
    for name in ("legals", "parties"):
        n, first = 0, True
        for path in sorted(glob.glob(f"raw/{name}/*.csv")):
            c = pd.read_csv(path, dtype=str, keep_default_na=False)
            c = c[c["document_id"].isin(ids)]
            n += len(c)
            c.to_csv(f"deeds_{name}.csv", mode="w" if first else "a", header=first, index=False)
            first = False
        print(name, n)


if __name__ == "__main__":
    main()
