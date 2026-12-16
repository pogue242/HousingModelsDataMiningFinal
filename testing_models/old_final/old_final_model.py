"""Old final model: hold-out 2025-01 to 2026-10. Nowcast vs forecast (everything frozen at the origin).

Usage: python old_final_model.py START_YEAR '<lgb params json>' LGB_WEIGHT [FEATURES]
FEATURES: ALL (default, the data before the DOF rolls) or NEW (with the rolls). Writes old_final_model_all.csv or old_final_model_new.csv.
"""
import sys, json
import numpy as np, pandas as pd
from catboost import CatBoostRegressor
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: base_features.py
import base_features as lib  # noqa: E402
lib.OUT = str(HERE.parents[1] / "best_models" / "data") + "/"  # parquet files from build_dataset.py
from base_features import *  # noqa: E402,F403
OUT = str(HERE) + "/"  # this script's outputs go next to it

START, PRM, W = int(sys.argv[1]), json.loads(sys.argv[2]), float(sys.argv[3])
FEATS_NAME = sys.argv[4] if len(sys.argv) > 4 else "ALL"
FEATS = {"ALL": ALL, "NEW": NEW}[FEATS_NAME]
base = load()
ORIGIN = 2024 * 12 + 10  # Nov 2024: newest month whose sales and ZHVI are known at the end of Dec 2024
s_now = add_features(base)
s_fc = add_features(base, cutoff_mi=ORIGIN)
tr = s_now[(s_now.date.dt.year >= START) & (s_now.date < "2025-01-01") & s_now.clean]
cat_cols = [c for c in FEATS if c in CATS]

def cb_X(df):
    X = df[FEATS].copy(); X[cat_cols] = X[cat_cols].fillna("NA").astype(str); return X

# segmented LightGBM (one per kind) blended with one CatBoost over all kinds
seg = {k: fit_lgb(tr[tr.kind == k], FEATS, "rel", rounds=2000, params=PRM) for k in ["sfr", "condo", "coop"]}
lgb_model = seg["sfr"][1]
cb = CatBoostRegressor(iterations=3000, learning_rate=0.08, depth=8, thread_count=12, verbose=0, random_seed=0, cat_features=cat_cols)
cb.fit(cb_X(tr), tr.rel)


def predict_rel(df):
    p = np.zeros(len(df))
    for k, (pred, _) in seg.items():
        mk = (df.kind == k).values
        if mk.any():
            p[mk] = pred(df[mk])
    return W * p + (1 - W) * cb.predict(cb_X(df))

# ZHVI forecasts for the forecast mode: value at the origin, plus optional trailing 12-month drift
zp = pd.read_parquet(lib.OUT + "zhvi.parquet")
zp["mi"] = zp.m.dt.year * 12 + zp.m.dt.month - 1
rows = []
te_now = s_now[s_now.date >= "2025-01-01"]
te_fc = s_fc[s_fc.date >= "2025-01-01"].copy()
rows += score(te_now, predict_rel(te_now) + te_now.log_zhvi.values, "nowcast (inputs up to 2 months before sale)", True)
both = te_now[te_now.clean_old]  # te_now is scored on new-clean rows; this keeps those also clean under the old cleaning
rows += score(both, predict_rel(both) + both.log_zhvi.values, "nowcast, sales clean under old and new cleaning", True)

# oracle index: forecast-mode features but the true ZHVI(m-2), isolates the cost of stale features
rows += score(te_fc, predict_rel(te_fc) + te_fc.log_zhvi.values, "forecast features + true index (oracle)")

def zhvi_at(mi):
    z = zp[zp.mi == mi].set_index("zip")
    return pd.concat({"sfr": np.log(z.sfr.fillna(z.sfrcondo)), "condo": np.log(z.condo.fillna(z.sfrcondo)),
                      "coop": np.log(z.condo.fillna(z.sfrcondo))}, names=["kind", "zip"]).swaplevel()

origin_val = zhvi_at(ORIGIN)
drift = (origin_val - zhvi_at(ORIGIN - 12)).rename("drift")
te_fc = te_fc.join(origin_val.rename("z0"), on=["zip", "kind"]).join(drift, on=["zip", "kind"])
te_fc["z0"] = te_fc.z0.fillna(te_fc.groupby(["borough", "kind"]).z0.transform("median"))
te_fc["drift"] = te_fc.drift.fillna(te_fc.groupby(["borough", "kind"]).drift.transform("median"))
te_fc["h"] = (te_fc.mi - LAG - ORIGIN).clip(lower=0)  # months the index must be projected
for name, k in [("flat", 0.0), ("half drift", 0.5), ("full drift", 1.0)]:
    z_hat = te_fc.z0 + k * te_fc.drift * te_fc.h / 12
    df = te_fc.assign(log_zhvi=z_hat)
    p = predict_rel(df) + z_hat.values
    rows += score(df, p, f"forecast, index {name}")
    for lo, hi in [(0, 6), (7, 12), (13, 24)]:
        mh = df.h.between(lo, hi).values
        rows += [{**score(df[mh], p[mh], f"   {name}, horizon {lo}-{hi} months")[0]}]
show(rows).to_csv(OUT + f"old_final_model_{FEATS_NAME.lower()}.csv", index=False)

imp = pd.Series(lgb_model.feature_importance("gain"), index=FEATS).sort_values(ascending=False)
print("\nLightGBM (1-3 family model) gain importance (share):"); print((imp / imp.sum()).round(3).head(20).to_string())
