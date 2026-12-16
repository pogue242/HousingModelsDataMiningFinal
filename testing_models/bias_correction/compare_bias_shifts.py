"""Bias shift comparison for one type (validation only): which correction for the rising price level works best?

Out-of-time LightGBM predictions for every year 2019-2024 (model trained to Y-1). For year Y the shift uses the median
errors of earlier years only:
  half last year (the round-1 rule), full / half mean of the last 2 years, full / half mean of the last 3 years.
Scored on Y = 2021-2024. Writes output/<kind>/results.csv. Usage: python compare_bias_shifts.py sfr|condo|coop
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403

kind = sys.argv[1]
out = HERE / "output" / kind
s, spec = type_data(kind)
feats = spec["features"]
preds, err = {}, {}
for y in range(2018, 2025):
    tr, ev = split(s, kind, val_year=y)
    p = fit_predict("lgb", tr, ev, feats)
    preds[y], err[y] = (ev, p), float(np.median(p - ev.rel.values))
    print(y, "median error", round(err[y], 4), flush=True)
for y in range(2021, 2025):
    ev, p = preds[y]
    m2, m3 = np.mean([err[y - 1], err[y - 2]]), np.mean([err[y - 1], err[y - 2], err[y - 3]])
    for name, b in [("raw", 0), ("half last year", err[y - 1] / 2), ("full mean 2 years", m2), ("half mean 2 years", m2 / 2),
                    ("full mean 3 years", m3), ("half mean 3 years", m3 / 2)]:
        record(out, {"variant": name, "kind": kind, "model": "lgb", "seed": 0, "train": f"2003-{y - 1}", "eval": f"{y}-{y}",
                     "n_train": 0, "n_eval": len(ev), "n_feats": len(feats), **score(ev.rel.values, p - b),
                     "params": json.dumps({"shift": round(float(b), 4)})})
print("done", flush=True)
