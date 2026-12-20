import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from paths import LIVE as LIVE_DIR, MONTHLY, PANELS

LIVE = "live" in sys.argv[1:]
ARGS = [a for a in sys.argv[1:] if a != "live"]
LEVEL = ARGS[0] if len(ARGS) > 0 else "zip_all"
REF = ARGS[1] if len(ARGS) > 1 else ("all_train_all_long" if LIVE else "train_all_long")
PARTS = sorted((PANELS / f"panel_{LEVEL}").glob("part_*.parquet"))
MAIN = (LIVE_DIR / f"live_{LEVEL}_{REF}.parquet") if LIVE else (MONTHLY / f"preds_{LEVEL}_all_12m_{REF}.parquet")
OUT = (LIVE_DIR / f"live_{LEVEL}_national.parquet") if LIVE else (MONTHLY / f"preds_{LEVEL}_all_12m_national.parquet")
MOM = ["all_r1", "all_r3", "all_r12"]
MAC = ["mac_mort30", "mac_mort30_chg12", "mac_unrate", "mac_unrate_chg12", "mac_cpi_yoy", "mac_term_spread",
       "mac_us_permits_yoy"]


def national_table():
    cols = ["date", "y_all_12m"] + MOM + MAC
    d = pd.concat([pd.read_parquet(f, columns=cols) for f in PARTS])
    return d.groupby("date").agg({**{c: "mean" for c in ["y_all_12m"] + MOM}, **{c: "first" for c in MAC}}).sort_index()


def full_forecasts(ref, N):
    g = ref.groupby("date")
    loc = ref["p_ar+ens_xs"] - g["p_ar+ens_xs"].transform("mean")
    res = ref[[c for c in ("date", "RegionID", "y_all_12m") if c in ref]].copy()
    for c in N:
        res[f"p_nat_{c}"] = ref["date"].map(N[c]).to_numpy() + loc.to_numpy()
    return res


def live(n):
    ref = pd.read_parquet(MAIN, columns=["date", "RegionID", "p_ar", "p_ar+ens_xs"])
    origin = ref["date"].max()
    ref = ref[ref["date"] == origin].reset_index(drop=True)
    known = n[n["y_all_12m"].notna()]
    tr = known.dropna(subset=MOM + MAC)
    te = n[n.index <= origin].ffill().loc[[origin]]
    mom = LinearRegression().fit(tr[MOM], tr["y_all_12m"])
    mac = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(tr[MOM + MAC], tr["y_all_12m"])
    N = pd.DataFrame({"ar": [ref["p_ar"].mean()], "momentum": mom.predict(te[MOM]),
                      "macro": mac.predict(te[MOM + MAC].fillna(tr[MOM + MAC].mean()))}, index=[origin])
    N["combo"] = (N["ar"] + N["macro"]) / 2
    res = full_forecasts(ref, N)
    res["train_last_date"] = known.index.max()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    res.to_parquet(OUT, index=False)
    print(f"origin {origin.date()}, {len(res):,} areas; national forecasts (points):",
          {k: round(100 * float(v.iloc[0]), 2) for k, v in N.items()})


def main():
    n = national_table()
    if LIVE:
        return live(n)
    ref = pd.read_parquet(MAIN, columns=["date", "RegionID", "y_all_12m", "p_ar", "p_ar+ens_xs"])
    g = ref.groupby("date")
    nat_ar = g["p_ar"].mean()
    out = []
    for Y in sorted(ref["date"].dt.year.unique()):
        cut = pd.Timestamp(f"{Y}-01-01") - pd.DateOffset(months=12)
        tr = n[(n.index < cut) & n["y_all_12m"].notna()].dropna(subset=MOM + MAC)
        te = n[(n.index >= f"{Y}-01-01") & (n.index < f"{Y + 1}-01-01")]
        te = te[te.index.isin(nat_ar.index)]
        mom = LinearRegression().fit(tr[MOM], tr["y_all_12m"])
        mac = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(tr[MOM + MAC], tr["y_all_12m"])
        o = pd.DataFrame({"ar": nat_ar.reindex(te.index), "momentum": mom.predict(te[MOM]),
                          "macro": mac.predict(te[MOM + MAC].ffill())}, index=te.index)
        o["combo"] = (o["ar"] + o["macro"]) / 2
        out.append(o)
    N = pd.concat(out)
    actual = g["y_all_12m"].mean().reindex(N.index)
    print("national part, typical miss (RMSE, points) over", len(N), "test months")
    print((100 * np.sqrt(((N.sub(actual, axis=0)) ** 2).mean())).round(2).to_string())
    print("\nby year:")
    print((100 * np.sqrt(((N.sub(actual, axis=0)) ** 2).groupby(N.index.year).mean())).round(2).to_string())

    res = full_forecasts(ref, N)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    res.to_parquet(OUT, index=False)
    y = res["y_all_12m"].to_numpy()
    print("\nfull zip forecasts (national version + main model's local part), RMSE points:")
    for c in N:
        print(f"  {c:9s} {100 * np.sqrt(np.mean((y - res[f'p_nat_{c}']) ** 2)):.3f}")


if __name__ == "__main__":
    main()
