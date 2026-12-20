import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from paths import MONTHLY, ROOT

WHAT = {"all": "all homes", "sfr": "single-family", "condo": "condos", "rent": "rent"}
DATASETS = ([("zip_all", "all", "published", "train_all_long", "train_all_cols61"),
             ("zip_all_raw", "all", "unsmoothed", "train_all_raw134", "train_all_raw61")]
            + [("zip_all", s, "published", "train_all_long", "train_all_cols61") for s in ("sfr", "condo", "rent")]
            + [(lv, s, "published", "train_all_fixed", "train_all_cols61") for lv in ("metro", "county") for s in WHAT]
            + [("city_all", s, "published", "train_all_long", None) for s in WHAT])
LEVEL = {"zip_all": "zip", "zip_all_raw": "zip", "metro": "metro", "county": "county", "city_all": "city"}

MODELS = {
    "main model": ("main", "p_ar+ens_xs"),
    "main model, 61 columns": ("c61", "p_ar+ens_xs"),
    "averaged national + main model": ("national", "p_nat_combo"),
    "no change": ("main", "p_zero"),
    "flat guess": ("main", "p_mean"),
    "momentum": ("main", "p_momentum"),
    "LightGBM alone": ("main", "p_lgbm"),
    "national trend only": ("main", "p_ar"),
    "ARIMA(1,1,0) per area": ("arima", "p_arima110"),
    "seasonal ARIMA(1,1,0)(1,0,0)12 per area": ("arima", "p_sarima"),
    "SARIMAX per area": ("arima", "p_sarimax"),
    "no split: ridge + LightGBM, 61 columns": ("nosplit", "p_ridge+lgbm"),
}
BASELINES = ["no change", "flat guess", "momentum", "LightGBM alone", "national trend only"]
ARIMAS = [m for m in MODELS if "ARIMA" in m]
NOSPLIT = [m for m in MODELS if m.startswith("no split")]

FOLDERS = {
    "best_models/main_model": (["main model"], None),
    "best_models/main_model_61": (["main model, 61 columns"], None),
    "best_models/national_average": (["averaged national + main model", "main model"], None),
    "testing_models/baseline": (BASELINES + ["main model"], None),
    "testing_models/arima": (["ARIMA(1,1,0) per area", "main model"], None),
    "testing_models/unsmoothed_index": (["main model", "main model, 61 columns"] + ARIMAS + BASELINES,
                                        ["every zip, unsmoothed index, all homes"]),
    "testing_models/no_split": (NOSPLIT + ["main model", "main model, 61 columns"], ["every zip, all homes"]),
    "testing_models/column_reduction": (["main model", "main model, 61 columns"],
                                        ["every zip, all homes"]),
    "testing_models/other_datasets": (["main model", "main model, 61 columns"], None),
}


def files(level, series, ref, c61):
    stem = f"preds_{level}_{series}_12m_"
    f = {"main": stem + ref, "arima": stem + "arima"}
    if c61:
        f["c61"] = stem + c61
    if series == "all" and level.startswith("zip_all"):
        f["national"] = stem + "national"
    if (level, series) == ("zip_all", "all"):
        f["nosplit"] = stem + "train_all_nosplit61"
    return f


def load(d, level, series, ref, c61, models):
    y = f"y_{series}_12m"
    base, have = None, []
    for key, fn in files(level, series, ref, c61).items():
        want = sorted({c for m, (k, c) in MODELS.items() if k == key and m in models})
        p = d / f"{fn}.parquet"
        if not p.exists() or (not want and key != "main"):
            continue
        names = pq.read_schema(p).names
        want = [c for c in want if c in names]
        if not want and key != "main":
            continue
        x = pd.read_parquet(p, columns=["date", "RegionID"] + ([y] if key == "main" else []) + want)
        x = x.rename(columns={c: f"{key}:{c}" for c in want})
        if key == "main":
            base = x
        elif base is not None:
            base = base.merge(x, on=["date", "RegionID"], how="left")
        have += [m for m, (k, c) in MODELS.items() if k == key and c in want and m in models]
    if base is None:
        return None, []
    return base[base[y].notna()].reset_index(drop=True), have


def scores(y, p, dates):
    e = y - p
    nat = pd.Series(p).groupby(dates).mean() - pd.Series(y).groupby(dates).mean()
    return {"rmse": 100 * np.sqrt(np.mean(e ** 2)), "mae": 100 * np.mean(np.abs(e)),
            "national_rmse": 100 * np.sqrt(np.mean(nat ** 2)),
            "direction_right": float(np.mean(np.sign(p) == np.sign(y)))}


def score_folder(d, models, only):
    res, by_year = [], []
    for level, series, index, ref, c61 in DATASETS:
        name = (f"every zip, unsmoothed index, {WHAT[series]}" if level == "zip_all_raw"
                else f"{'every zip' if level == 'zip_all' else LEVEL[level]}, {WHAT[series]}")
        if only and name not in only:
            continue
        base, have = load(d, level, series, ref, c61, models)
        if base is None or not [m for m in have if m != "main model" or models == ["main model"]]:
            continue
        y = f"y_{series}_12m"
        cols = {m: f"{MODELS[m][0]}:{MODELS[m][1]}" for m in have}
        base = base.dropna(subset=list(cols.values()))
        yr = base["date"].dt.year
        info = {"dataset": name, "level": LEVEL[level], "home_type": series, "index": index}
        for window, mask in (("2022-2025", yr.between(2022, 2025)), ("all", yr.notna())):
            b = base[mask.to_numpy()]
            for m, c in cols.items():
                res.append({**info, "model": m, "window": window, "year_from": int(b["date"].dt.year.min()),
                            "year_to": int(b["date"].dt.year.max()), "rows": len(b), "areas": b["RegionID"].nunique(),
                            **scores(b[y].to_numpy(), b[c].to_numpy(), b["date"].to_numpy())})
        for Y, b in base.groupby(yr):
            for m, c in cols.items():
                by_year.append({**info, "model": m, "year": int(Y), "rows": len(b),
                                **scores(b[y].to_numpy(), b[c].to_numpy(), b["date"].to_numpy())})
        print(f"  {name}: {len(base):,} rows, models {have}", flush=True)
    return pd.DataFrame(res), pd.DataFrame(by_year)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds-dir", default=str(MONTHLY))
    ap.add_argument("--only", default="", help="comma list of output folders to rebuild (default: all)")
    a = ap.parse_args()
    d = Path(a.preds_dir)
    for folder, (models, only) in FOLDERS.items():
        if a.only and folder not in a.only.split(","):
            continue
        print(folder, flush=True)
        R, B = score_folder(d, models, only)
        if R.empty:
            print("  nothing to score")
            continue
        out = ROOT / folder
        out.mkdir(parents=True, exist_ok=True)
        R.round(4).to_csv(out / "results.csv", index=False)
        B.round(4).to_csv(out / "by_year.csv", index=False)


if __name__ == "__main__":
    main()
