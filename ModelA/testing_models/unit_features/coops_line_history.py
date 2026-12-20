"""Co-ops, unit features round 2 (best_models/code/condo_unit_features.py) on top of lean + all unit-number features (11.58% on 2024).
LightGBM seeds 0-1, train 2003-2023 validate 2024; the best variant and the 03 set also on 2023.
Run from this folder: python coops_line_history.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403
import condo_unit_features as F  # noqa: E402

OUT = HERE / "output" / "coops_line_history"
lean = json.loads((HERE / "lean_features_coops.json").read_text())["keep"]
s = F.add(fix_values(data())[lambda d: d.kind == "coop"])
print("coverage:", {k: round(float(s[k].notna().mean()), 3) for k in F.ALLHIST + F.GAP + F.SAMEFLOOR}, flush=True)
base = lean + F.V1
variants = [("03 unit features", base), ("+ line all history", base + F.ALLHIST), ("+ floor gap", base + F.GAP),
            ("+ same-floor comps", base + F.SAMEFLOOR), ("+ all v2", base + F.ALLHIST + F.GAP + F.SAMEFLOOR)]
tr, ev = split(s, "coop")
res = {}
for name, feats in variants:
    res[name] = np.mean([score(ev.rel.values, evaluate(OUT, name, "coop", tr, ev, feats, seed=sd))["MdAPE"] for sd in [0, 1]])
best = min(res, key=res.get)
feats = dict(variants)[best]
print("best:", best, round(res[best], 4), flush=True)
tr, ev = split(s, "coop", val_year=2023)
for name in dict.fromkeys(["03 unit features", best]):
    evaluate(OUT, name, "coop", tr, ev, dict(variants)[name])
