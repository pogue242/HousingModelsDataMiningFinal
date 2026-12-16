"""Co-ops, unit features round 3 (best_models/code/coop_unit_features.py) on top of the set chosen by coops_line_history.py
(lean + unit-number features + line comps over all history, 49 features).
LightGBM seeds 0-1, validate 2024; best variant and base also on 2023. The rule fixed before the run: keep the new
features only if the best variant beats the base by more than 0.1 pt on 2024 and is also better on 2023.
Run from this folder: python coops_unit_history.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403
import coop_unit_features as F  # noqa: E402

OUT = HERE / "output" / "coops_unit_history"
lean = json.loads((HERE / "lean_features_coops.json").read_text())["keep"]
s = F.add(fix_values(data())[lambda d: d.kind == "coop"])
new = F.UNIT + F.BLDGALL + F.LINESIZE2
print("coverage:", {k: round(float(s[k].notna().mean()), 3) for k in new}, flush=True)
base = lean + F.F2.V1 + F.F2.ALLHIST  # the 49-feature set chosen by coops_line_history.py
variants = [("base", base), ("+ unit all-history mean", base + F.UNIT), ("+ building all history", base + F.BLDGALL),
            ("+ line maintenance and baths", base + F.LINESIZE2), ("+ all v3", base + new)]
tr, ev = split(s, "coop")
res = {}
for name, feats in variants:
    res[name] = np.mean([score(ev.rel.values, evaluate(OUT, name, "coop", tr, ev, feats, seed=sd))["MdAPE"] for sd in [0, 1]])
best = min(res, key=res.get)
print("best:", best, round(res[best], 4), "| base", round(res["base"], 4), flush=True)
tr, ev = split(s, "coop", val_year=2023)
r23 = {name: score(ev.rel.values, evaluate(OUT, name, "coop", tr, ev, dict(variants)[name]))["MdAPE"]
       for name in dict.fromkeys(["base", best])}
keep = best != "base" and res[best] < res["base"] - 0.001 and r23[best] < r23["base"]
print("keep the new features:", keep, flush=True)
