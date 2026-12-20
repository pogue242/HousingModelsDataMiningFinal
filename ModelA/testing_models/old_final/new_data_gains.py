"""Gains from the new data (DOF assessment rolls, Staten Island ACRIS) and where the error still is.

LightGBM only (CatBoost skipped to keep the run short). Every comparison is scored on the same sales:
those clean under both the old and the new cleaning.
  A: validate 2024, one model, adding one change at a time.
  B: hold-out 2025-01 to 2026-10, one LightGBM per type (as in the final model), old data vs new data.
  C: error breakdown of B's new model, next to the old model on the same sales.
Writes new_data_gains.csv (A and B) and new_data_errors.csv (C).
"""
import time
import numpy as np, pandas as pd
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: base_features.py
import base_features as lib  # noqa: E402
lib.OUT = str(HERE.parents[1] / "best_models" / "data") + "/"  # parquet files from build_dataset.py
from base_features import *  # noqa: E402,F403
OUT = str(HERE) + "/"  # this script's outputs go next to it

t_all = time.time()
base = load()
print("clean sales: old cleaning", int(base.clean_old.sum()), "| new", int(base.clean.sum()),
      "| Staten Island newly flagged:", int((base.clean_old & ~base.clean & (base.borough == 5)).sum()), flush=True)
s_new = add_features(base)
s_old = add_features(base.assign(clean=base.clean_old))  # comps and prior sales built with the old cleaning
print("roll coverage by kind (unit size / dated value):",
      s_new.groupby("kind")[["roll_log_sqft", "roll_log_mv"]].apply(lambda d: d.notna().mean()).round(3).to_dict("index"), flush=True)
common = (s_new.clean & s_new.clean_old).values


def fit_predict(s, tr_mask, te_mask, cols, seg=False, rounds=800, params=None):
    t0 = time.time()
    tr, te = s[tr_mask], s[te_mask]
    p = np.zeros(len(te))
    groups = [("sfr",), ("condo",), ("coop",)] if seg else [None]
    for g in groups:
        trk = tr if g is None else tr[tr.kind == g[0]]
        mk = np.ones(len(te), bool) if g is None else (te.kind == g[0]).values
        pred, _ = fit_lgb(trk, cols, "rel", rounds=rounds, params=params)
        p[mk] = pred(te[mk])
    print(f"   fit {time.time() - t0:.0f}s", flush=True)
    return p + te.log_zhvi.values


def table(te, p, name):
    rows = [{"model": name, "segment": "all", **metrics(te.y.values, p)}]
    for col, vals in [("kind", ["sfr", "condo", "coop"]), ("borough", [1, 2, 3, 4, 5])]:
        for v in vals:
            m = (te[col] == v).values
            rows.append({"model": name, "segment": f"{col}={v}", **metrics(te.y.values[m], p[m])})
    return rows


rows = []
# ---- A: validation 2024 ----
va = (s_new.date.dt.year == 2024).values
tr_new = ((s_new.date < "2024-01-01") & s_new.clean).values
tr_old = ((s_old.date < "2024-01-01") & s_old.clean_old).values
fast = {"learning_rate": 0.08}
runs = [("A1 old data (old cleaning, old features)", s_old, tr_old, ALL),
        ("A2 + Staten Island ACRIS cleaning", s_new, tr_new, ALL),
        ("A3 + roll unit size and share", s_new, tr_new, ALL + ROLL),
        ("A4 + roll market value (all new data)", s_new, tr_new, NEW)]
te_a = s_new[va & common]
for name, s, trm, cols in runs:
    print(name, flush=True)
    p = fit_predict(s, trm, va & common, cols, params=fast)
    rows += table(te_a, p, name)
    print(f"   MdAPE {np.median(np.abs(np.exp(p - te_a.y.values) - 1)):.2%}", flush=True)

# ---- B: hold-out 2025-26, one LightGBM per type ----
ho = (s_new.date >= "2025-01-01").values
best = {"feature_fraction": 0.5}
preds = {}
for name, s, cl, cols in [("B old data", s_old, "clean_old", ALL), ("B new data", s_new, "clean", NEW)]:
    print(name, flush=True)
    trm = ((s.date < "2025-01-01") & s[cl]).values
    preds[name] = fit_predict(s, trm, ho & common, cols, seg=True, rounds=1500, params=best)
    rows += table(s_new[ho & common], preds[name], name)
    print(f"   MdAPE {np.median(np.abs(np.exp(preds[name] - s_new.y.values[ho & common]) - 1)):.2%}", flush=True)
show(rows).to_csv(OUT + "new_data_gains.csv", index=False)

# ---- C: where the error is (hold-out, new model vs old model on the same sales) ----
te = s_new[ho & common].copy()
te["e_new"] = preds["B new data"] - te.y.values
te["e_old"] = preds["B old data"] - te.y.values
te["boro"] = te.borough.map({1: "Manhattan", 2: "Bronx", 3: "Brooklyn", 4: "Queens", 5: "Staten Island"})
te["unit_size"] = np.where(te.kind == "sfr", "n/a", np.where(te.log_r_sqft.notna() | te.log_gsf.notna() | te.roll_log_sqft.notna(),
                                                             "known", "unknown"))
te["size_source"] = np.where(te.kind == "sfr", "n/a", np.where(te.log_r_sqft.notna() | te.log_gsf.notna(), "DOF/Realtor",
                                                               np.where(te.roll_log_sqft.notna(), "roll only", "none")))
te["price_decile"] = pd.qcut(te.y, 10, labels=[f"d{i}" for i in range(1, 11)])
te["prior_sale"] = te.prev_rel.notna()
te["acris_covered"] = te.acris_match
te["miss_over_50"] = np.abs(np.exp(te.e_new) - 1) > 0.5
tot_new, tot_old = np.abs(te.e_new).sum(), np.abs(te.e_old).sum()


def breakdown(by):
    g = te.groupby(by, observed=True)
    out = pd.DataFrame({  # rows and error share are fractions of the hold-out; MdAPE and bias are per group
        "rows": g.size() / len(te),
        "err_share_new": g.e_new.apply(lambda e: np.abs(e).sum()) / tot_new,
        "MdAPE_old": g.e_old.apply(lambda e: np.median(np.abs(np.exp(e) - 1))),
        "MdAPE_new": g.e_new.apply(lambda e: np.median(np.abs(np.exp(e) - 1))),
        "bias_new": g.e_new.apply(lambda e: np.exp(np.median(e)) - 1),
        "over50_new": g.miss_over_50.mean()})
    out["change_pts"] = (out.MdAPE_new - out.MdAPE_old) * 100
    return out.reset_index().rename(columns={by: "group"}).assign(by=by)


parts = [breakdown(b) for b in ["kind", "boro", "unit_size", "size_source", "price_decile", "prior_sale", "acris_covered"]]
te["boro_kind"] = te.boro + " " + te.kind
parts.append(breakdown("boro_kind"))
nb = breakdown("neighborhood")
parts.append(nb[nb.rows > 0.003].sort_values("err_share_new", ascending=False).head(12))
err = pd.concat(parts, ignore_index=True)
err.to_csv(OUT + "new_data_errors.csv", index=False)
pd.set_option("display.width", 220)
print(err.to_string(float_format=lambda x: f"{x:.3f}"))
big = te[te.miss_over_50]
print(f"\nmisses > 50%: {len(big) / len(te):.1%} of sales, {np.abs(big.e_new).sum() / tot_new:.1%} of error; "
      f"over-predicted {(big.e_new > 0).mean():.0%}; sold under half the zip index {(big.rel < np.log(0.5)).mean():.0%}; "
      f"no ACRIS record {(~big.acris_match).mean():.0%}; by kind {big.kind.value_counts(normalize=True).round(2).to_dict()}")
print(f"total {time.time() - t_all:.0f}s")
