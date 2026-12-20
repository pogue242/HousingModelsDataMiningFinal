import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from paths import LIVE, ROOT, raw

OUT = ROOT / "best_models" / "predictions"
WHAT = {"all": "all homes", "sfr": "single-family", "condo": "condos", "rent": "rent"}
DATASETS = ([("zip_all", "all", "train_all_long", "zip_all_homes"),
             ("zip_all_raw", "all", "train_all_raw134", "zip_all_homes_unsmoothed")]
            + [("zip_all", s, "train_all_long", f"zip_{s}") for s in ("sfr", "condo", "rent")]
            + [(lv, s, "train_all_fixed", f"{lv}_{'all_homes' if s == 'all' else s}")
               for lv in ("metro", "county") for s in WHAT]
            + [("city_all", s, "train_all_long", f"city_{'all_homes' if s == 'all' else s}") for s in WHAT])
LEVEL_FILE = {"zip_all": "Zip", "zip_all_raw": "Zip", "metro": "Metro", "county": "County", "city_all": "City"}
SERIES_FILE = {"sfr": "zhvi_uc_sfr_tier_0.33_0.67_sm_sa_month", "condo": "zhvi_uc_condo_tier_0.33_0.67_sm_sa_month",
               "all": "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month", "rent": "zori_uc_sfrcondomfr_sm_month"}
META = ["RegionID", "RegionName", "State", "StateName", "City", "Metro", "CountyName"]


def pct(log_change):
    return 100 * (np.exp(log_change) - 1)


def zillow_meta(level, series, origin):
    name = "zhvi_uc_sfrcondo_tier_0.33_0.67_month" if level == "zip_all_raw" else SERIES_FILE[series]
    f = raw("zillow") / f"{LEVEL_FILE[level]}_{name}.csv"
    if not f.exists():
        return None
    head = pd.read_csv(f, nrows=0).columns
    col = f"{origin:%Y-%m-%d}"
    m = pd.read_csv(f, usecols=[c for c in META + [col] if c in head], dtype={"RegionName": str})
    if "State" not in m and "StateName" in m:
        m["State"] = m["StateName"]
    m = m.drop(columns=[c for c in ("StateName", "RegionName") if c in m])
    m[col] = m[col].round(0)
    return m.rename(columns={col: "value_at_forecast_month"})


def one(level, series, ref, name, live_dir):
    f_live = live_dir / f"live_{level}_{series}_{ref}.parquet"
    f_pend = live_dir / f"pending_{level}_{series}_{ref}.parquet"
    if not f_live.exists():
        print(f"  {name}: no {f_live.name}, skipped")
        return None
    lv = pd.read_parquet(f_live, columns=["date", "RegionID", "RegionName", "p_ar", "p_ar+ens_xs"])
    origin = lv["date"].max()
    lv = lv[lv["date"] == origin]
    out = pd.DataFrame({"RegionID": lv["RegionID"].to_numpy(), "RegionName": lv["RegionName"].to_numpy()})
    meta = zillow_meta(level, series, origin)
    if meta is not None:
        out = out.merge(meta, on="RegionID", how="left")
    out["forecast_made"] = f"{origin:%Y-%m-%d}"
    out["forecast_for"] = f"{origin + pd.offsets.MonthEnd(12):%Y-%m-%d}"
    p = lv["p_ar+ens_xs"].to_numpy()
    out["change_pct"] = pct(p).round(2)
    out["national_trend_pct"] = pct(lv["p_ar"].mean()).round(2)
    out["local_part_points"] = (100 * (p - p.mean())).round(2)
    if "value_at_forecast_month" in out:
        out["forecast_value"] = (out["value_at_forecast_month"] * np.exp(p)).round(0)
    if (level, series) == ("zip_all", "all"):
        for col, fn, c in (("change_pct_61_columns", f"live_{level}_{series}_train_all_cols61.parquet", "p_ar+ens_xs"),
                           ("change_pct_averaged_national", f"live_{level}_national.parquet", "p_nat_combo")):
            if (live_dir / fn).exists():
                x = pd.read_parquet(live_dir / fn, columns=["date", "RegionID", c])
                x = x[x["date"] == origin]
                out[col] = out["RegionID"].map(x.set_index("RegionID")[c]).pipe(pct).round(2)
    out = out.sort_values("change_pct", ascending=False, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT / f"{name}.csv", index=False)
    print(f"  {name}: {len(out):,} areas from {origin.date()}, average area {pct(p.mean()):+.2f}%")

    path = [lv[["date", "p_ar+ens_xs"]]]
    if f_pend.exists():
        path.insert(0, pd.read_parquet(f_pend, columns=["date", "p_ar+ens_xs"]))
    path = pd.concat(path)
    g = path.groupby("date")["p_ar+ens_xs"]
    return pd.DataFrame({"dataset": name, "forecast_made": g.mean().index.strftime("%Y-%m-%d"),
                         "forecast_for": (g.mean().index + pd.offsets.MonthEnd(12)).strftime("%Y-%m-%d"),
                         "areas": g.size().to_numpy(), "average_change_pct": pct(g.mean().to_numpy()).round(2),
                         "share_of_areas_falling": g.apply(lambda s: (s < 0).mean()).round(3).to_numpy(),
                         "rule": np.where(g.mean().index == origin, "live: every known outcome",
                                          "walk-forward: outcomes known a year before the forecast year")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live-dir", default=str(LIVE))
    a = ap.parse_args()
    paths = [one(lv, s, ref, name, Path(a.live_dir)) for lv, s, ref, name in DATASETS]
    paths = [p for p in paths if p is not None]
    if paths:
        pd.concat(paths, ignore_index=True).to_csv(OUT / "monthly_path.csv", index=False)


if __name__ == "__main__":
    main()
