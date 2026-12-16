"""Booster comparison for one type, on its chosen features (best_models/config/<type>/features.json).

Train 2003-2023, validate 2024 (or start year from argv). Steps:
  A: LightGBM, CatBoost, XGBoost; blends on a 0.25 grid and equal three-way blends.
  B: 6 LightGBM settings.
  C: training start 2003 / 2010 / 2015 (LightGBM, best setting from B).
Writes output/<kind>/: results.csv, preds_val.parquet, errors.csv (error breakdown of the best single model).
Usage: python compare_boosters.py sfr|condo|coop
"""
import itertools
import xgboost as xgb
from catboost import CatBoostRegressor
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403

kind = sys.argv[1]
OUT = HERE / "output" / kind
spec = json.loads((MODELS / DIRS[kind] / "features.json").read_text())
feats = spec["features"]
cat_cols = [c for c in feats if c in CATS]

s, _ = type_data(kind)  # value fixes, feature module, momentum, local comps as features.json says
tr, ev = split(s, kind)
y = ev.rel.values


def row(name, p, secs=0, params=None, **kw):
    record(OUT, {"variant": name, "kind": kind, "model": name.split()[0], "seed": 0, "train": "2003-2023", "eval": "2024-2024",
                 "n_train": len(tr), "n_eval": len(ev), "n_feats": len(feats), **score(y, p), "fit_s": round(secs),
                 "params": json.dumps(params or {}), **kw})


def cb_X(d):
    X = d[feats].copy()
    X[cat_cols] = X[cat_cols].fillna("NA").astype(str)
    return X


preds = {}
# ---- A: three boosters ----
preds["lgb"], secs, _ = run_lgb(tr, ev, feats)
row("lgb", preds["lgb"], secs, {"feature_fraction": 0.5})

t0 = time.time()
cb = CatBoostRegressor(iterations=1500, learning_rate=0.1, depth=8, thread_count=12, verbose=0, random_seed=0,
                       cat_features=cat_cols, train_dir=str(OUT / "catboost_info"))
cb.fit(cb_X(tr), tr.rel)
preds["cb"] = cb.predict(cb_X(ev))
row("cb", preds["cb"], time.time() - t0, {"iterations": 1500, "learning_rate": 0.1, "depth": 8})

t0 = time.time()
cats = {c: sorted(tr[c].fillna("NA").astype(str).unique()) for c in cat_cols}
xp = dict(tree_method="hist", max_depth=10, learning_rate=0.05, subsample=0.8, colsample_bytree=0.5, min_child_weight=20,
          reg_lambda=1.0, max_cat_to_onehot=1, nthread=12, seed=0)
bst = xgb.train(xp, xgb.DMatrix(to_lgb(tr, feats, cats), tr.rel, enable_categorical=True), num_boost_round=1500)
preds["xgb"] = bst.predict(xgb.DMatrix(to_lgb(ev, feats, cats), enable_categorical=True))
row("xgb", preds["xgb"], time.time() - t0, {**xp, "rounds": 1500})

names = list(preds)
for a, b in itertools.combinations(names, 2):
    for w in [0.25, 0.5, 0.75]:
        row(f"blend {w:.2f} {a} + {1 - w:.2f} {b}", w * preds[a] + (1 - w) * preds[b])
for combo in itertools.combinations(names, 3):
    row("blend equal " + " + ".join(combo), np.mean([preds[n] for n in combo], axis=0))
pd.DataFrame({"idx": ev.index, **preds}).to_parquet(OUT / "preds_val.parquet")

# ---- B: LightGBM settings ----
settings = [{"num_leaves": 63}, {"num_leaves": 511, "min_data_in_leaf": 100}, {"min_data_in_leaf": 20}, {"min_data_in_leaf": 200},
            {"feature_fraction": 0.3}, {"learning_rate": 0.03, "rounds": 2500}]
best = ({"feature_fraction": 0.5}, score(y, preds["lgb"])["MdAPE"])
for st in settings:
    st = dict(st)
    rounds = st.pop("rounds", 1500)
    p, secs, _ = run_lgb(tr, ev, feats, rounds=rounds, params=st)
    row("lgb setting", p, secs, {"feature_fraction": 0.5, **st, "rounds": rounds})
    if score(y, p)["MdAPE"] < best[1]:
        best = ({"feature_fraction": 0.5, **st, "rounds": rounds}, score(y, p)["MdAPE"])

# ---- C: training start year ----
bp = dict(best[0])
rounds = bp.pop("rounds", 1500)
for start in [2003, 2010, 2015]:
    trs, _ = split(s, kind, start=start)
    evaluate(OUT, f"lgb start {start}", kind, trs, ev, feats, rounds=rounds, params=bp)

# ---- error breakdown of the best single model ----
bestname = min(["lgb", "cb", "xgb"], key=lambda n: score(y, preds[n])["MdAPE"])
e = pd.DataFrame({"e": preds[bestname] - y, "boro": ev.borough.values, "decile": pd.qcut(ev.y, 10, labels=False).values + 1,
                  "prior_sale": ev.prev_rel.notna().values, "realtor": ev.realtor_match.values, "acris": ev.acris_match.values})
parts = []
for by in ["boro", "decile", "prior_sale", "realtor", "acris"]:
    g = e.groupby(by).e
    parts.append(pd.DataFrame({"by": by, "rows": g.size() / len(e), "err_share": g.apply(lambda x: x.abs().sum()) / e.e.abs().sum(),
                               "MdAPE": g.apply(lambda x: np.median(np.abs(np.exp(x) - 1))),
                               "bias": g.apply(lambda x: np.exp(np.median(x)) - 1)}).reset_index().rename(columns={by: "group"}))
pd.concat(parts).assign(model=bestname).to_csv(OUT / "errors.csv", index=False)
print("done", flush=True)
