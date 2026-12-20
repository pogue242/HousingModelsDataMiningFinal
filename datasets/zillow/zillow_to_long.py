import argparse
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent


def to_long(path: Path) -> pd.DataFrame:
    w = pd.read_csv(path, dtype={"RegionName": str})
    months = [c for c in w.columns if c[:2] in ("19", "20") and c[4:5] == "-"]
    meta = [c for c in w.columns if c not in months and c != "SizeRank"]
    long = w.melt(id_vars=meta, value_vars=months, var_name="date", value_name="value").dropna(subset=["value"])
    long["date"] = pd.to_datetime(long["date"])
    return long.sort_values(["RegionID", "date"], ignore_index=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", default="Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    f = Path(a.file) if Path(a.file).exists() else HERE / a.file
    d = to_long(f)
    print(f"{f.name}: {d['RegionID'].nunique():,} areas, {len(d):,} rows, "
          f"{d['date'].min():%Y-%m} to {d['date'].max():%Y-%m}")
    if a.out:
        d.to_csv(a.out, index=False)
