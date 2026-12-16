"""Condos: do the co-op unit features (floor, line comps, line size proxies; best_models/code/condo_unit_features.py)
help condos too? Condos already have the roll unit size, so the expected gain is smaller (floor, view, line premium).
LightGBM on the lean condo set (lean_features_condos.json), seeds 0-1, train 2003-2023, validate 2024; best also on 2023.
Run from this folder: python condos_unit_number.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403
import condo_unit_features as F  # noqa: E402

OUT = HERE / "output" / "condos_unit_number"
lean = json.loads((HERE / "lean_features_condos.json").read_text())["keep"]
s = F.add(fix_values(data())[lambda d: d.kind == "condo"])
print("coverage:", {k: round(float(s[k].notna().mean()), 3) for k in ["floor", "line_key", "line_rel_120m", "line_log_r_sqft", "floor_rel_120m"]}, flush=True)
F1 = F.F1
variants = [("lean base", lean), ("+ floor", lean + F1.FLOOR), ("+ line comps", lean + F1.LINE), ("+ line size proxies", lean + F1.SIZE),
            ("+ 03 unit features", lean + F.V1), ("+ 03 + v2 unit features", lean + F.V1 + F.ALLHIST + F.GAP + F.SAMEFLOOR)]
tr, ev = split(s, "condo")
res = {}
for name, feats in variants:
    res[name] = np.mean([score(ev.rel.values, evaluate(OUT, name, "condo", tr, ev, feats, seed=sd))["MdAPE"] for sd in [0, 1]])
best = min(res, key=res.get)
print("best:", best, round(res[best], 4), "| lean base", round(res["lean base"], 4), flush=True)
tr, ev = split(s, "condo", val_year=2023)
for name in dict.fromkeys(["lean base", best]):
    evaluate(OUT, name, "condo", tr, ev, dict(variants)[name])
