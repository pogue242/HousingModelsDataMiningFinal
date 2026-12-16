"""Co-op unit features parsed from the unit number (DOF sales unit_n), plus line-level comps and size proxies.

floor, floor_frac, is_ph, is_combined: from the unit number, e.g. "12A" -> floor 12 line A; "1508" -> floor 15 line 08;
  "B1508" -> floor 15 line B08; "PHA" -> penthouse on the top floor; "5CD" -> combined unit.
line_rel_120m / line_n_120m: mean rel of clean sales in the same building and line (same layout on other floors),
  at least LAG months older, over 10 years. Uses lib.window_mean like the other comps.
bldg_rel_60m / bldg_n_60m: the same for the whole building over 5 years (the base comps use 24 months).
line_log_r_sqft / line_r_beds: median Realtor size and beds over units of the same building and line (no prices).
"""
import re
import numpy as np
import pandas as pd
import base_features as lib

UNIT = re.compile(r"^(?:(\d{1,2})([A-Z]{1,3})|(\d{1,2})(\d\d)|([A-Z])(\d{1,2})(\d\d)|PH([A-Z0-9]*))$")


def parse_unit(u):
    """-> (floor, line, is_ph, is_combined); floor/line None when the format doesn't say."""
    u = re.sub(r"[\s\-#.]|^APT", "", str(u or "").upper())
    m = UNIT.match(u)
    if not m:
        return None, None, False, False
    g = m.groups()
    if g[0]:
        return int(g[0]), g[1], False, len(g[1]) > 1
    if g[2]:
        return int(g[2]), g[3], False, False
    if g[4]:
        return int(g[5]), g[4] + g[6], False, False
    return None, "PH" + g[7], True, False


def add(s):
    s = s.copy()
    p = pd.DataFrame([parse_unit(u) for u in s.unit_n], index=s.index, columns=["floor", "line", "is_ph", "is_combined"])
    top = s.numfloors.fillna(p.floor.max())
    s["floor"] = p.floor.where((p.floor >= 0) & (p.floor <= top + 2)).astype(float)
    s.loc[p.is_ph, "floor"] = s.numfloors[p.is_ph]
    s["floor_frac"] = s.floor / s.numfloors
    s["is_ph"] = p.is_ph.astype(float)
    s["is_combined"] = p.is_combined.astype(float)
    s["line_key"] = np.where(p.line.notna(), s.bldg + "_" + p.line.fillna(""), None)
    look = s.mi - lib.LAG
    src = s[s.clean & s.line_key.notna()]
    s["line_rel_120m"], s["line_n_120m"] = lib.window_mean(src, s, "line_key", look, 120)
    s["bldg_rel_60m"], s["bldg_n_60m"] = lib.window_mean(s[s.clean], s, "bldg", look, 60)
    g = s[s.line_key.notna()].groupby("line_key")
    s["line_log_r_sqft"] = s.line_key.map(g.log_r_sqft.median())
    s["line_r_beds"] = s.line_key.map(g.r_beds.median())
    return s


FLOOR = ["floor", "floor_frac", "is_ph", "is_combined"]
LINE = ["line_rel_120m", "line_n_120m"]
BLDG60 = ["bldg_rel_60m", "bldg_n_60m"]
SIZE = ["line_log_r_sqft", "line_r_beds"]

if __name__ == "__main__":  # self-check of the parser
    for u, want in [("12A", (12, "A", False, False)), ("5CD", (5, "CD", False, True)), ("1508", (15, "08", False, False)),
                    ("B1508", (15, "B08", False, False)), ("PHA", (None, "PHA", True, False)), ("2-C", (2, "C", False, False)),
                    ("206", (2, "06", False, False)), ("A11", (None, None, False, False)), ("", (None, None, False, False)),
                    ("UPPER", (None, None, False, False))]:
        assert parse_unit(u) == want, (u, parse_unit(u), want)
    print("parse_unit ok")
