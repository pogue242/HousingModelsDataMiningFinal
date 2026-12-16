"""Shared code for the per-type experiments in models/<type>/<NN_run>/.

Builds on base_features.py (imported as lib: load, add_features, fit_lgb, metrics), reading best_models/data/.
Validation protocol: train on clean sales from `start` to `val_year - 1`, score clean sales of `val_year` (default 2024).
The 2025-26 hold-out is only scored for finalists (test=True).
Every result row is written to the run's results.csv and appended to models/results.csv.
"""
import sys, time, json
from pathlib import Path
import numpy as np
import pandas as pd

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))
import base_features as lib  # noqa: E402
from base_features import NEW, CATS, metrics, fit_lgb, to_lgb  # noqa: E402,F401

MODELS = CODE.parent  # best_models/
lib.OUT = str(MODELS / "data") + "/"  # parquet files written by build_dataset.py
CACHE = MODELS / "data" / "features.parquet"
DIRS = {"sfr": "config/houses", "condo": "config/condos", "coop": "config/coops"}  # settings per type


def data():
    """lib.load() + lib.add_features() on all sales, cached (about 1 GB in memory)."""
    if not CACHE.exists():
        t0 = time.time()
        lib.add_features(lib.load()).to_parquet(CACHE)
        print(f"built feature cache in {time.time() - t0:.0f}s", flush=True)
    return pd.read_parquet(CACHE)


def split(s, kind, start=2003, val_year=2024, test=False):
    """(train, eval) frames for one kind. test=True: train start..2024, eval the 2025-26 hold-out."""
    k = s[(s.kind == kind) & s.clean]
    yr = k.date.dt.year
    if test:
        return k[(yr >= start) & (yr <= 2024)], k[yr >= 2025]
    return k[(yr >= start) & (yr < val_year)], k[yr == val_year]


def score(y, pred):
    """metrics() plus the median signed error as a % (negative = valued too low)."""
    e = pred - y
    return {**metrics(y, pred), "bias": float(np.exp(np.median(e)) - 1)}


def run_lgb(tr, ev, feats, seed=0, rounds=1500, params=None, target="rel"):
    """Fit LightGBM on rel, return predicted rel on ev and fit seconds."""
    t0 = time.time()
    p = {"feature_fraction": 0.5, "seed": seed, **(params or {})}
    pred, m = fit_lgb(tr, feats, target, rounds=rounds, params=p)
    return pred(ev), time.time() - t0, m


def record(run_dir, row, preds=None):
    """Append one result row to <run_dir>/results.csv and models/results.csv."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    inside = run_dir.resolve().is_relative_to(MODELS)  # runs outside best_models/ (testing_models/) skip the shared file
    row = {"run": str(run_dir.resolve().relative_to(MODELS)) if inside else run_dir.name, "when": time.strftime("%Y-%m-%d %H:%M"), **row}
    for f in [run_dir / "results.csv"] + ([MODELS / "results.csv"] if inside else []):  # rewrite whole file so differing columns stay aligned
        old = pd.read_csv(f) if f.exists() else None
        pd.concat([old, pd.DataFrame([row])], ignore_index=True).to_csv(f, index=False)
    print({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in row.items() if k not in ("run", "when")}, flush=True)


def fix_values(s):
    """0 = unknown in PLUTO front/depth; years_since_alter over 200 comes from junk alteration years (1201 etc.)."""
    s = s.copy()
    for c in ["lotfront", "lotdepth", "bldgfront", "bldgdepth"]:
        s[c] = s[c].where(s[c] > 0)
    s["years_since_alter"] = s.years_since_alter.where(s.years_since_alter <= 200)
    return s


def nonmarket(s):
    """Candidate non-market rules (houses 17/19). estate: estate party on either side (missing party data = no).
    drop40: sold more than 40% below the index-adjusted prior clean sale (prev_rel is date-safe, but the rule uses the
    sale's own price, so applying it to the scored set flatters the score)."""
    estate = s.seller_estate.eq(True) | s.buyer_estate.eq(True)
    drop40 = (s.rel < s.prev_rel - 0.5).fillna(False)
    return {"none": pd.Series(False, index=s.index), "estate": estate, "drop40": drop40, "both": estate | drop40}


def evaluate(run_dir, name, kind, tr, ev, feats, seed=0, rounds=1500, params=None, **extra):
    """Fit one LightGBM, score it on ev, record the row. Returns predicted rel."""
    p, secs, _ = run_lgb(tr, ev, feats, seed, rounds, params)
    yrs = lambda d: f"{d.date.dt.year.min()}-{d.date.dt.year.max()}"
    record(run_dir, {"variant": name, "kind": kind, "model": "lgb", "seed": seed, "train": yrs(tr), "eval": yrs(ev),
                     "n_train": len(tr), "n_eval": len(ev),
                     "n_feats": len(feats), **score(ev.rel.values, p), "fit_s": round(secs),
                     "params": json.dumps(params or {}), **extra})
    return p


def fit_predict(model, tr, ev, feats, params=None, rounds=1500, seed=0, train_dir=None, keep=None):
    """Fit one booster on tr.rel and return predicted rel on ev. model: lgb | cb | xgb (settings as in boost.py).
    keep: optional list; the fitted model (and, for xgb, its category lists) is appended to it."""
    params = dict(params or {})
    cat_cols = [c for c in feats if c in CATS]
    if model == "lgb":
        p, _, m = run_lgb(tr, ev, feats, seed, rounds, params)
        if keep is not None:
            keep.append(m)
        return p
    if model == "cb":
        from catboost import CatBoostRegressor
        X = lambda d: d[feats].assign(**{c: d[c].fillna("NA").astype(str) for c in cat_cols})
        cb = CatBoostRegressor(**{"iterations": 1500, "learning_rate": 0.1, "depth": 8, **params}, thread_count=12, verbose=0,
                               random_seed=seed, cat_features=cat_cols, train_dir=train_dir or "/tmp/catboost_info")
        cb.fit(X(tr), tr.rel)
        if keep is not None:
            keep.append(cb)
        return cb.predict(X(ev))
    if model == "xgb":
        import xgboost as xgb
        cats = {c: sorted(tr[c].fillna("NA").astype(str).unique()) for c in cat_cols}
        xp = {"tree_method": "hist", "max_depth": 10, "learning_rate": 0.05, "subsample": 0.8, "colsample_bytree": 0.5,
              "min_child_weight": 20, "reg_lambda": 1.0, "max_cat_to_onehot": 1, "nthread": 12, "seed": seed, **params}
        bst = xgb.train(xp, xgb.DMatrix(to_lgb(tr, feats, cats), tr.rel, enable_categorical=True), num_boost_round=rounds)
        if keep is not None:
            keep.append((bst, cats))
        return bst.predict(xgb.DMatrix(to_lgb(ev, feats, cats), enable_categorical=True))
    raise ValueError(model)


def type_data(kind, cutoff_mi=None, base=None):
    """Cached features for one type with everything its features.json asks for (value fixes, feature module, momentum).
    cutoff_mi (forecast mode): features are rebuilt so rows after the cutoff only see sales up to the cutoff month
    (lib's cutoff mode for comps, prior sale and roll value; the feature module sees each row's month capped at
    cutoff + LAG, so its windows end at the cutoff too). base: a lib.load() frame to use instead (for checks)."""
    spec = json.loads((MODELS / DIRS[kind] / "features.json").read_text())
    if cutoff_mi is None and base is None:
        s = data()
    else:
        s = lib.add_features(lib.load() if base is None else base, cutoff_mi=cutoff_mi)
    s = fix_values(s)[lambda d: d.kind == kind]
    mi = s.mi
    if cutoff_mi is not None:
        s = s.assign(mi=s.mi.clip(upper=cutoff_mi + lib.LAG))
    if spec.get("feature_module"):
        mod = MODELS / spec["feature_module"]
        sys.path.insert(0, str(mod.parent))
        s = __import__(mod.stem).add(s)
    if spec.get("momentum"):
        import momentum
        s = momentum.add(s)
    if spec.get("local_comps"):
        import local_comps
        s = local_comps.add(s)
    s["mi"] = mi
    return s, spec
