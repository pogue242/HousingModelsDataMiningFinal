"""Co-ops: unit-number features (best_models/code/unit_number_features.py) on top of the lean feature set (lean_features_coops.json).
LightGBM, seeds 0-1, train 2003-2023 validate 2024; the base and all-features variants also on 2023 (train 2003-2022).
Run from this folder: python coops_unit_number.py
"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: training.py and the feature files
from training import *  # noqa: E402,F403
import unit_number_features as F  # noqa: E402

OUT = HERE / "output" / "coops_unit_number"
lean = json.loads((HERE / "lean_features_coops.json").read_text())["keep"]
s = F.add(fix_values(data()))
c = s[s.kind == "coop"]
print("coverage on co-ops:", {k: round(float(c[k].notna().mean()), 3) for k in ["floor", "line_key", "line_rel_120m", "line_log_r_sqft", "line_r_beds"]},
      "| PH", round(float(c.is_ph.mean()), 4), "| combined", round(float(c.is_combined.mean()), 4), flush=True)
ALLX = F.FLOOR + F.LINE + F.BLDG60 + F.SIZE
variants = [("lean base", lean), ("+ floor", lean + F.FLOOR), ("+ line comps", lean + F.LINE), ("+ bldg 60m comps", lean + F.BLDG60),
            ("+ line size proxies", lean + F.SIZE), ("+ all unit features", lean + ALLX)]
tr, ev = split(s, "coop")
for name, feats in variants:
    for seed in [0, 1]:
        evaluate(OUT, name, "coop", tr, ev, feats, seed=seed)
tr, ev = split(s, "coop", val_year=2023)
for name, feats in [variants[0], variants[-1]]:
    evaluate(OUT, name, "coop", tr, ev, feats)
