"""Baseline model comparison: single vs segmented, small LightGBM tuning, CatBoost, hedonic ridge, blends. Validate on 2024.

Usage: python model_comparison.py START_YEAR (run data_ablation.py first: it writes feat.parquet)
"""
import sys, time
import numpy as np, pandas as pd
from catboost import CatBoostRegressor
from sklearn.compose import make_column_transformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: base_features.py
import base_features as lib  # noqa: E402
lib.OUT = str(HERE.parents[1] / "best_models" / "data") + "/"  # parquet files from build_dataset.py
from base_features import *  # noqa: E402,F403
OUT = str(HERE) + "/"  # this script's outputs (feat.parquet, results CSV) go next to it

START = int(sys.argv[1])
s = pd.read_parquet(OUT + "feat.parquet")
tr = s[(s.date.dt.year >= START) & (s.date.dt.year < 2024) & s.clean]
va = s[s.date.dt.year == 2024]
rows, preds = [], {}


def log(name, p, by_kind=True):
    preds[name] = p
    rows.extend(score(va, p, name, by_kind))
    print(f"{name}: {rows[-4 if by_kind else -1]['MdAPE']:.2%}", flush=True)


# 1. LightGBM single, small grid
grid = {"lgb a (255 leaves, min 50)": {},
        "lgb b (511 leaves, min 30)": {"num_leaves": 511, "min_data_in_leaf": 30},
        "lgb c (127 leaves, min 100)": {"num_leaves": 127, "min_data_in_leaf": 100},
        "lgb d (255 leaves, min 50, ff 0.5)": {"feature_fraction": 0.5}}
for name, prm in grid.items():
    t0 = time.time()
    pred, _ = fit_lgb(tr, ALL, "rel", rounds=2000, params={"learning_rate": 0.04, **prm})
    log(name, pred(va) + va.log_zhvi.values)
    print(f"   {time.time() - t0:.0f}s", flush=True)
best = min(grid, key=lambda n: next(r["MdAPE"] for r in rows if r["model"] == n and r["segment"] == "all"))
best_prm = {"learning_rate": 0.04, **grid[best]}
print("best lgb:", best, flush=True)

# 2. Segmented LightGBM (one model per kind, same params)
p = np.zeros(len(va))
for k in ["sfr", "condo", "coop"]:
    pred, _ = fit_lgb(tr[tr.kind == k], ALL, "rel", rounds=2000, params=best_prm)
    mk = (va.kind == k).values
    p[mk] = pred(va[mk]) + va.log_zhvi.values[mk]
log("lgb segmented (3 models)", p)

# 3. CatBoost single
t0 = time.time()
cat_cols = [c for c in ALL if c in CATS]
def cb_X(df):
    X = df[ALL].copy()
    X[cat_cols] = X[cat_cols].fillna("NA").astype(str)
    return X
cb = CatBoostRegressor(iterations=3000, learning_rate=0.08, depth=8, loss_function="RMSE", thread_count=12,
                       verbose=0, random_seed=0, cat_features=cat_cols)
cb.fit(cb_X(tr), tr.rel)
log("catboost", cb.predict(cb_X(va)) + va.log_zhvi.values)
print(f"   {time.time() - t0:.0f}s", flush=True)

# 4. Hedonic ridge (linear baseline) on rel
num = [c for c in ALL if c not in CATS]
cats_lin = ["kind", "code", "zip", "building_class_at_time_of_sale"]
X_tr, X_va = tr[num + cats_lin].copy(), va[num + cats_lin].copy()
X_tr[cats_lin] = X_tr[cats_lin].fillna("NA").astype(str); X_va[cats_lin] = X_va[cats_lin].fillna("NA").astype(str)
ridge = make_pipeline(make_column_transformer(
    (make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), num),
    (OneHotEncoder(handle_unknown="ignore", min_frequency=20), cats_lin)), Ridge(alpha=1.0))
ridge.fit(X_tr, tr.rel)
log("hedonic ridge", ridge.predict(X_va) + va.log_zhvi.values)

# 5. Blends (weights picked on this same validation year, so slightly optimistic)
for w in [0.3, 0.5, 0.7]:
    log(f"blend {w:.1f} lgb + {1 - w:.1f} catboost", w * preds[best] + (1 - w) * preds["catboost"])
log("blend 0.45 lgb + 0.45 cat + 0.1 ridge", 0.45 * preds[best] + 0.45 * preds["catboost"] + 0.1 * preds["hedonic ridge"])
log("blend segmented 0.5 + catboost 0.5", 0.5 * preds["lgb segmented (3 models)"] + 0.5 * preds["catboost"])

show(rows).to_csv(OUT + "model_comparison.csv", index=False)
pd.DataFrame(preds, index=va.index).to_parquet(OUT + "model_comparison_preds.parquet")
