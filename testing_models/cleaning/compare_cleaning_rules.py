"""Non-market cleaning test for houses (validation only). Rules: estate sales, drop40 (> 40% below the
index-adjusted prior sale), both. Training drops the flagged sales; each fit is scored twice: on all eval sales
(comparable with every earlier number) and on the kept sales only (what the cleaned score would report).
LightGBM (final.json settings) x 2 seeds x 2023/2024, plus the final 3-booster blend on 2024.
Usage (from this folder): python compare_cleaning_rules.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403

out = HERE / "output" / "compare_cleaning_rules"
s, spec = type_data("sfr")
feats = spec["features"]
cfg = json.loads((MODELS / DIRS["sfr"] / "final.json").read_text())
masks = nonmarket(s)
lgb_m = cfg["members"][0]


def rec(name, model, seed, tr, ev, flag, p, secs, val_year):
    for scored, keep in [("all", slice(None)), ("kept", ~flag.loc[ev.index].values)]:
        e = ev[keep]
        record(out, {"variant": name, "scored": scored, "kind": "sfr", "model": model, "seed": seed,
                     "train": f"2003-{val_year - 1}", "eval": f"{val_year}-{val_year}", "n_train": len(tr), "n_eval": len(e),
                     "n_flag_eval": int(flag.loc[ev.index].sum()), "n_feats": len(feats),
                     **score(e.rel.values, p[keep]), "fit_s": secs})


for val_year in [2024, 2023]:
    tr0, ev = split(s, "sfr", val_year=val_year)
    for name, flag in masks.items():
        tr = tr0[~flag.loc[tr0.index]]
        for seed in [0, 1]:
            t0 = time.time()
            p = fit_predict("lgb", tr, ev, feats, lgb_m["params"], lgb_m["rounds"], seed)
            rec(name, "lgb", seed, tr, ev, flag, p, round(time.time() - t0), val_year)

tr0, ev = split(s, "sfr", val_year=2024)
for name, flag in masks.items():
    tr = tr0[~flag.loc[tr0.index]]
    t0 = time.time()
    p = np.mean([fit_predict(m["model"], tr, ev, feats, m.get("params"), m.get("rounds", 1500),
                             train_dir=str(out / "catboost_info")) for m in cfg["members"]], axis=0)
    rec(name, "lgb+cb+xgb", 0, tr, ev, flag, p, round(time.time() - t0), 2024)
print("done", flush=True)
