import numpy as np
import pandas as pd

from paths import raw

RAW = raw("acs")


def read(prefix, kind):
    frames = []
    for f in sorted(RAW.glob(f"{prefix}_{kind}_*.csv")):
        d = pd.read_csv(f, dtype=str)
        if kind == "county":
            d["key"] = d["state"].str.zfill(2) + d["county"].str.zfill(3)
        else:
            d["key"] = d["zip code tabulation area"].str.zfill(5)
        d = d.drop(columns=[c for c in ("state", "county", "zip code tabulation area") if c in d])
        num = [c for c in d.columns if c != "key"]
        d[num] = d[num].apply(pd.to_numeric, errors="coerce")
        d[num] = d[num].where(d[num] >= 0)
        d["vintage"] = int(f.stem.rsplit("_", 1)[1])
        frames.append(d)
    return pd.concat(frames, ignore_index=True).drop_duplicates(["key", "vintage"])


def features(kind):
    a = read("acs5hh", kind).merge(read("acs5", kind)[["key", "vintage", "units"]], on=["key", "vintage"],
                                    how="left").sort_values(["key", "vintage"]).reset_index(drop=True)
    hh = a["households"].where(a["households"] > 0)
    f = pd.DataFrame({"key": a["key"], "vintage": a["vintage"]})
    lhh, lpop, lun = np.log(hh), np.log(a["pop"].where(a["pop"] > 0)), np.log(a["units"].where(a["units"] > 0))
    g = a["key"]
    f["hh_log_households"] = lhh
    f["hh_g1"] = lhh - lhh.groupby(g).shift(1)
    f["hh_g3"] = lhh - lhh.groupby(g).shift(3)
    f["hh_minus_pop_g1"] = f["hh_g1"] - (lpop - lpop.groupby(g).shift(1))
    f["hh_minus_pop_g3"] = f["hh_g3"] - (lpop - lpop.groupby(g).shift(3))
    f["hh_minus_units_g3"] = f["hh_g3"] - (lun - lun.groupby(g).shift(3))
    f["hh_size"] = a["avg_hh_size"]
    f["hh_size_chg3"] = a["avg_hh_size"] - a["avg_hh_size"].groupby(g).shift(3)
    f["hh_size_own"] = a["avg_hh_size_own"]
    f["hh_size_rent"] = a["avg_hh_size_rent"]
    f["hh_alone_share"] = a["alone_hh"] / hh
    f["hh_alone_chg3"] = f["hh_alone_share"] - f["hh_alone_share"].groupby(g).shift(3)
    f["hh_family_share"] = a["family_hh"] / hh
    f["hh_roommate_share"] = a["nonfam_not_alone"] / hh
    f["hh_kids_share"] = a["hh_with_kids"] / hh
    f["hh_kids_chg3"] = f["hh_kids_share"] - f["hh_kids_share"].groupby(g).shift(3)
    f["hh_median_age"] = a["median_age"]
    f["hh_age_chg3"] = a["median_age"] - a["median_age"].groupby(g).shift(3)
    for c in ["hh_g1", "hh_g3", "hh_minus_pop_g1", "hh_minus_pop_g3", "hh_minus_units_g3"]:
        f[c] = f[c].clip(-0.5, 0.5)
    return f
