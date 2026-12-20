import json

import numpy as np
import pandas as pd

import names
import sources as S

OUT = S.DATA
COLS = {"main": "p_ar+ens_xs", "ar": "p_ar", "lgbm": "p_lgbm", "rel": "p_ar+lgbm_rel", "mom": "p_momentum"}
MODEL = {"metro": "The metro model", "county": "The county model", "city": "The city model",
         "zip": "The main model (every zip, with census & school data)"}
REF = {"zip": ("zip_all", "train_all_long"), "metro": ("metro", "train_all_fixed"),
       "county": ("county", "train_all_fixed"), "city": ("city_all", "train_all_long")}


def lf(name):
    return S.LIVE / f"live_{name}.parquet"


def designs(lv):
    f, ref = REF[lv]
    D = {"main": [(lf(f"{f}_all_{ref}"), None)]}
    if lv == "zip":
        D["main"] += [(lf("zip_all_national"), ["p_nat_combo"]), (lf("zip_all_arima"), ["p_arima110"])]
        D["cols61"] = [(lf("zip_all_train_all_cols61"), None), (lf("zip_all_train_all_nosplit61"), ["p_ridge+lgbm"])]
        D["raw_main"] = [(lf("zip_all_raw_all_train_all_raw134"), None), (lf("zip_all_raw_national"), ["p_nat_combo"]),
                         (lf("zip_all_raw_arima"), ["p_arima110", "p_sarima", "p_sarimax"])]
        D["raw61"] = [(lf("zip_all_raw_train_all_raw61"), None)]
    elif lv != "city":
        D["cols61"] = [(lf(f"{f}_all_train_all_cols61"), None)]
    for s in ("sfr", "condo", "rent"):
        D[s] = [(lf(f"{f}_{s}_{ref}"), None)]
        if lv != "city":
            D[s + "61"] = [(lf(f"{f}_{s}_train_all_cols61"), None)]
    return D


def live_designs(lv, ids):
    out = {}
    for dk, files in designs(lv).items():
        if not files[0][0].exists():
            continue
        cols, keys = [], []
        for path, want in files:
            if not path.exists():
                print("   missing", path.name)
                continue
            d = pd.read_parquet(path).drop_duplicates("RegionID").set_index("RegionID")
            for c in (want or [c for c in d.columns if c.startswith("p_")]):
                nm = names.model_name(c)
                if c not in d.columns or nm is None or nm[0] in keys:
                    continue
                v = d[c].reindex(ids).to_numpy(dtype="float64")
                if np.isfinite(v).any():
                    keys.append(nm[0])
                    cols.append(v)
        A = np.stack(cols)
        np.where(np.isfinite(A), np.clip(np.round(A * 10000), -32767, 32767), -32768).astype("<i2").tofile(OUT / f"live_{lv}__{dk}.bin")
        out[dk] = {"models": keys, "nat": {k: round(float(np.nanmean(c)), 5) for k, c in zip(keys, cols)},
                   "areas": {k: int(np.isfinite(c).sum()) for k, c in zip(keys, cols)}}
        print(f"   {lv} {dk}: {len(keys)} live models", keys)
    return out


def main():
    meta = json.load(open(OUT / "meta.json"))
    meta["live"] = {}
    for lv in ("metro", "county", "city", "zip"):
        f, ref = REF[lv]
        d = pd.read_parquet(lf(f"{f}_all_{ref}")).drop_duplicates("RegionID").set_index("RegionID")
        ids = json.load(open(OUT / f"regions_{lv}.json"))["id"]
        out = {k: [None if not np.isfinite(x) else round(float(x), 5) for x in d[c].reindex(ids).to_numpy()] for k, c in COLS.items()}
        main_ = d[COLS["main"]]
        n = int(np.isfinite(main_.reindex(ids).to_numpy()).sum())
        origin = str(pd.Timestamp(d["date"].iloc[0]).date())
        m = meta["months"].index(origin) if origin in meta["months"] else None
        out.update({"origin": origin, "originIdx": m, "nat": float(d[COLS["ar"]].mean()),
                    "lgbmMean": float(d[COLS["lgbm"]].mean()), "model": MODEL[lv]})
        json.dump(out, open(OUT / f"live_{lv}.json", "w"), separators=(",", ":"))
        meta["live"][lv] = {"origin": origin, "originIdx": m, "areas": n, "model": MODEL[lv], "train_rows": None,
                            "train_last_date": str(pd.Timestamp(d["train_last_date"].iloc[0]).date()) if "train_last_date" in d else None,
                            "national_part": float(main_.mean()), "share_down": float((main_ < 0).mean()),
                            "median_forecast": float(main_.median()), "designs": live_designs(lv, ids)}
        print(lv, origin, n, "areas on the map with a live forecast of", len(d))
    json.dump(meta, open(OUT / "meta.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
