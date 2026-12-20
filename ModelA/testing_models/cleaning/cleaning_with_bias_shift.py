"""Non-market training cleaning (compare_cleaning_rules.py, rule `both`) combined with the bias shift, houses, validation only.
Out-of-time LightGBM (final.json settings, seeds 0 and 1, predictions averaged) for each year 2018-2024, trained to Y-1
with and without the cleaning. All clean sales of Y are scored (scoring set unchanged). The shift for year Y uses only
the median out-of-time errors of earlier years. Scored on Y = 2021-2024.
Usage (from this folder): python cleaning_with_bias_shift.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403

out = HERE / "output" / "cleaning_with_bias_shift"
s, spec = type_data("sfr")
feats = spec["features"]
m = json.loads((MODELS / DIRS["sfr"] / "final.json").read_text())["members"][0]
flag = nonmarket(s)["both"]

for clean in ["none", "both"]:
    preds, err = {}, {}
    for y in range(2018, 2025):
        tr, ev = split(s, "sfr", val_year=y)
        if clean == "both":
            tr = tr[~flag.loc[tr.index]]
        p = np.mean([fit_predict("lgb", tr, ev, feats, m["params"], m["rounds"], seed) for seed in [0, 1]], axis=0)
        preds[y], err[y] = (ev, p, len(tr)), float(np.median(p - ev.rel.values))
        print(clean, y, "median error", round(err[y], 4), flush=True)
    for y in range(2021, 2025):
        ev, p, ntr = preds[y]
        m2, m3 = np.mean([err[y - 1], err[y - 2]]), np.mean([err[y - 1], err[y - 2], err[y - 3]])
        for name, b in [("raw", 0), ("half last year", err[y - 1] / 2), ("full last year", err[y - 1]),
                        ("full mean 2 years", m2), ("full mean 3 years", m3), ("half mean 3 years", m3 / 2)]:
            record(out, {"variant": f"{clean} / {name}", "clean": clean, "shift_rule": name, "kind": "sfr", "model": "lgb",
                         "seed": "0+1", "train": f"2003-{y - 1}", "eval": f"{y}-{y}", "n_train": ntr, "n_eval": len(ev),
                         "n_feats": len(feats), **score(ev.rel.values, p - b), "params": json.dumps({"shift": round(b, 4)})})
print("done", flush=True)
