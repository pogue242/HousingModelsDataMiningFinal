import numpy as np
import pandas as pd

from paths import raw

RAW = raw("acs")


def load(kind):
    frames = []
    for f in sorted(RAW.glob(f"acs5_{kind}_*.csv")):
        v = int(f.stem.rsplit("_", 1)[1])
        d = pd.read_csv(f, dtype=str)
        if kind == "county":
            d["key"] = d["state"].str.zfill(2) + d["county"].str.zfill(3)
        else:
            d["key"] = d["zip code tabulation area"].str.zfill(5)
        num = [c for c in d.columns if c not in ("key", "state", "county", "zip code tabulation area")]
        d[num] = d[num].apply(pd.to_numeric, errors="coerce")
        d[num] = d[num].where(d[num] >= 0)
        d["vintage"] = v
        frames.append(d.drop(columns=[c for c in ("state", "county", "zip code tabulation area") if c in d]))
    a = pd.concat(frames, ignore_index=True).drop_duplicates(["key", "vintage"])
    for c in ["civ_lf", "unemployed", "pop25", "bachelors", "masters", "prof_deg", "doctorate"]:
        if c not in a:
            a[c] = np.nan
    a = a.sort_values(["key", "vintage"])
    f = pd.DataFrame({"key": a["key"], "vintage": a["vintage"]})
    f["acs_log_income"] = np.log(a["med_income"])
    f["acs_rent_to_income"] = 12 * a["med_rent"] / a["med_income"]
    f["acs_value_to_income"] = a["med_value"] / a["med_income"]
    f["acs_rent_burden"] = a["rent_burden_med"]
    f["acs_owner_share"] = a["owner_occ"] / a["occupied"]
    f["acs_vacancy"] = a["vacant"] / a["units"]
    f["acs_unemp"] = a["unemployed"] / a["civ_lf"]
    f["acs_college"] = (a[["bachelors", "masters", "prof_deg", "doctorate"]].sum(axis=1, min_count=1)) / a["pop25"]
    f["acs_bldg_age"] = a["vintage"] - a["med_year_built"].where(a["med_year_built"] >= 1800)
    f["acs_log_pop"] = np.log(a["pop"].where(a["pop"] > 0))
    g = f.groupby("key")
    lp = np.log(a["pop"].where(a["pop"] > 0))
    f["acs_income_g1"] = f["acs_log_income"] - g["acs_log_income"].shift(1)
    f["acs_income_g3"] = f["acs_log_income"] - g["acs_log_income"].shift(3)
    f["acs_pop_g1"] = lp - lp.groupby(a["key"]).shift(1)
    f["acs_rent_g1"] = np.log(a["med_rent"]) - np.log(a["med_rent"]).groupby(a["key"]).shift(1)
    return f
