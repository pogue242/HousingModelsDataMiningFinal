import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from fetch import fetch

COLS = ["area_fips", "agglvl_code", "year", "qtr", "month1_emplvl", "month2_emplvl", "month3_emplvl", "avg_wkly_wage"]


def api_quarter(y, q):
    tmp = OUT / f"_api_{y}_q{q}.csv"
    fetch(f"https://data.bls.gov/cew/data/api/{y}/{q}/industry/10.csv", tmp)
    if not tmp.exists():
        return
    d = pd.read_csv(tmp, dtype={"area_fips": str})
    d = d[(d["own_code"] == 0) & (d["agglvl_code"] == 70)]
    d[COLS].to_csv(OUT / f"{y}_q{q}.csv", index=False)
    tmp.unlink()


def old_year(y):
    z = OUT / f"_{y}.zip"
    fetch(f"https://data.bls.gov/cew/data/files/{y}/xls/{y}_all_county_high_level.zip", z)
    with zipfile.ZipFile(z) as zf:
        for name in zf.namelist():
            stem = name.rsplit(".", 1)[0]
            q = stem[-1]
            if not (stem[-3:-1] == str(y)[2:] and q in "1234"):
                continue
            d = pd.read_excel(io.BytesIO(zf.read(name)), dtype=str)
            d = d[(d["Own"] == "0") & (d["NAICS"] == "10") & (d["Area Type"] == "County")]
            emp = [c for c in d.columns if c.endswith("Employment")]
            o = pd.DataFrame({"area_fips": d["St"].str.zfill(2) + d["Cnty"].str.zfill(3), "agglvl_code": 70,
                              "year": y, "qtr": int(q)})
            for i, c in enumerate(emp, 1):
                o[f"month{i}_emplvl"] = pd.to_numeric(d[c], errors="coerce").to_numpy()
            o["avg_wkly_wage"] = pd.to_numeric(d["Average Weekly Wage"], errors="coerce").to_numpy()
            o.to_csv(OUT / f"{y}_q{q}.csv", index=False)
    z.unlink()


def main():
    for y in range(2000, pd.Timestamp.today().year + 1):
        if all((OUT / f"{y}_q{q}.csv").exists() for q in range(1, 5)):
            continue
        if y < 2014:
            old_year(y)
        else:
            for q in range(1, 5):
                if not (OUT / f"{y}_q{q}.csv").exists():
                    api_quarter(y, q)
        print(y, "done", flush=True)


if __name__ == "__main__":
    main()
