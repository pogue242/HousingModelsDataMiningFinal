"""Co-op unit features, round 3: on top of condo_unit_features.py (add).

unit_rel_all / unit_n_all: mean rel and count of all earlier clean sales of the same unit (prev_rel is only the last one).
bldg_rel_all / bldg_n_all: building comps over all history (300 months).
line_log_hoa / line_r_baths: median Realtor maintenance (log) and full baths over the building line; maintenance follows
  the unit's shares, so it is another size proxy (no prices).
Same date rule as every comp: clean sales at least lib.LAG months older.
"""
import sys
from pathlib import Path
import numpy as np
import base_features as lib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import condo_unit_features as F2  # noqa: E402


def add(s):
    s = F2.add(s)
    look = s.mi - lib.LAG
    src = s[s.clean]
    s["unit_rel_all"], s["unit_n_all"] = lib.window_mean(src, s, "unit_key", look, 300)
    s["bldg_rel_all"], s["bldg_n_all"] = lib.window_mean(src, s, "bldg", look, 300)
    g = s[s.line_key.notna()].assign(lh=np.log(s.r_hoa_fee.where(s.r_hoa_fee > 0))).groupby("line_key")
    s["line_log_hoa"] = s.line_key.map(g.lh.median())
    s["line_r_baths"] = s.line_key.map(g.r_full_baths.median())
    return s


UNIT = ["unit_rel_all", "unit_n_all"]
BLDGALL = ["bldg_rel_all", "bldg_n_all"]
LINESIZE2 = ["line_log_hoa", "line_r_baths"]
