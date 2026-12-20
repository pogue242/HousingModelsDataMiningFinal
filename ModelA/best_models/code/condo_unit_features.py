"""Co-op unit features, round 2: on top of unit_number_features.py (add).

line_rel_all / line_n_all: line comps over all history (300 months) instead of 10 years.
line_floor_gap: this unit's floor minus the mean floor of the line comps (120 months); tells the model whether the comps were higher up.
floor_rel_120m / floor_n_120m: comps on the same floor of the same building (other lines), 10 years.
Same date rule as every comp: clean sales at least lib.LAG months older.
"""
import sys
from pathlib import Path
import numpy as np
import base_features as lib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unit_number_features as F1  # noqa: E402


def add(s):
    s = F1.add(s)
    look = s.mi - lib.LAG
    src = s[s.clean & s.line_key.notna()]
    s["line_rel_all"], s["line_n_all"] = lib.window_mean(src, s, "line_key", look, 300)
    fl = src[src.floor.notna()].assign(rel=lambda d: d.floor)  # window_mean averages `rel`: feed it the floor
    mean_floor, _ = lib.window_mean(fl, s, "line_key", look, 120)
    s["line_floor_gap"] = s.floor - mean_floor
    s["floor_key"] = np.where(s.floor.notna(), s.bldg + "_f" + s.floor.round().astype("Int64").astype(str), None)
    s["floor_rel_120m"], s["floor_n_120m"] = lib.window_mean(s[s.clean & s.floor_key.notna()], s, "floor_key", look, 120)
    return s


V1 = F1.FLOOR + F1.LINE + F1.BLDG60 + F1.SIZE
ALLHIST = ["line_rel_all", "line_n_all"]
GAP = ["line_floor_gap"]
SAMEFLOOR = ["floor_rel_120m", "floor_n_120m"]
