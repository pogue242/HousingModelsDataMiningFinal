"""Throwaway test library: date-safe features, LightGBM/CatBoost fits, metrics."""
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb

OUT = str(Path(__file__).resolve().parent) + "/"
LAG = 2  # months between a sale and the newest information a feature may use (recording + ZHVI publication lag)
CATS = ["kind", "code", "building_class_at_time_of_sale", "zip", "neighborhood", "bldgclass", "zonedist1"]


def load():
    s = pd.read_parquet(OUT + "table.parquet")
    s["mi"] = s.date.dt.year * 12 + s.date.dt.month - 1
    s["cell"] = (np.floor(s.latitude / 0.0036).astype("Int64").astype(str) + "_"
                 + np.floor(s.longitude / 0.0048).astype("Int64").astype(str) + "_" + s.kind)
    s["bldg"] = s.pluto_bbl.fillna(s.bbl).astype("int64").astype(str)
    s["clean"] = ~s.acris_flag & s.rel.between(np.log(0.25), np.log(4)) & (s.sale_price < 50e6)
    # the cleaning before the Staten Island ACRIS rows existed (no flag could fire there), for like-for-like comparisons
    s["clean_old"] = ~(s.acris_flag & (s.borough != 5)) & s.rel.between(np.log(0.25), np.log(4)) & (s.sale_price < 50e6)
    s["cal_month"] = s.date.dt.month
    s["log_gsf"] = np.log(s.gross_square_feet)
    s["log_r_sqft"] = np.log(s.r_sqft)
    return s.sort_values("date").reset_index(drop=True)


def window_mean(src, rows, key, look_mi, width):
    """Mean and count of src.rel for the same key over months (look_mi - width, look_mi]."""
    agg = src.groupby([key, "mi"]).rel.agg(["sum", "count"]).reset_index().sort_values("mi")
    agg[["csum", "ccnt"]] = agg.groupby(key)[["sum", "count"]].cumsum()
    q = pd.DataFrame({key: rows[key].values, "hi": look_mi.values, "lo": (look_mi - width).values, "i": np.arange(len(rows))})
    out = []
    for col in ["hi", "lo"]:
        a = pd.merge_asof(q.sort_values(col), agg[[key, "mi", "csum", "ccnt"]].rename(columns={"mi": col}),
                          on=col, by=key, direction="backward").sort_values("i")
        out.append(a[["csum", "ccnt"]].fillna(0).values)
    d = out[0] - out[1]
    n = pd.Series(d[:, 1], index=rows.index)
    return pd.Series(d[:, 0], index=rows.index) / n.replace(0, np.nan), n


def add_features(s, cutoff_mi=None):
    """Prior-sale and comps features. Each row only sees clean sales at least LAG months older.

    cutoff_mi: forecast mode. Rows after the cutoff only see information up to the cutoff.
    """
    look = s.mi - LAG
    if cutoff_mi is not None:
        look = look.clip(upper=cutoff_mi)
    src = s[s.clean]
    s = s.copy()
    s["bldg_rel_24m"], s["bldg_n_24m"] = window_mean(src, s, "bldg", look, 24)
    s["cell_rel_12m"], s["cell_n_12m"] = window_mean(src, s, "cell", look, 12)
    s["cell_rel_36m"], s["cell_n_36m"] = window_mean(src, s, "cell", look, 36)
    # prior sale of the same unit (any clean sale up to `look`)
    ps = src[["unit_key", "mi", "rel", "y"]].rename(columns={"mi": "prev_mi", "rel": "prev_rel", "y": "prev_y"}).sort_values("prev_mi")
    q = pd.DataFrame({"unit_key": s.unit_key.values, "prev_mi": look.values, "i": np.arange(len(s))}).sort_values("prev_mi")
    a = pd.merge_asof(q, ps.assign(m2=ps.prev_mi), on="prev_mi", by="unit_key", direction="backward").sort_values("i")
    s["prev_rel"] = a.prev_rel.values
    s["months_since_prev"] = (s.mi - a.m2).values
    # DOF market value from the newest final roll published by the look month: the FY F roll comes out around
    # May 25 of F-1, so from June of year Y the FY Y+1 roll is known. No roll before FY2009 (look before June 2008).
    fy = (look // 12 + (look % 12 + 1 >= 6)).clip(upper=2027).where(lambda f: f >= 2009)
    mv = pd.read_parquet(OUT + "roll_mv.parquet")
    j = pd.DataFrame({"bbl": s.bbl.values, "fy": fy.values}).merge(mv.astype({"fy": "float64"}), on=["bbl", "fy"], how="left")
    s["roll_log_mv"] = np.log(j.mv.values)
    return s


BASE = ["borough", "kind", "code", "building_class_at_time_of_sale", "zip", "neighborhood", "t", "cal_month",
        "log_gsf", "land_square_feet", "year_built", "residential_units", "total_units", "log_zhvi"]
PLUTO = ["latitude", "longitude", "bldgarea", "lotarea", "numfloors", "unitsres", "unitstotal", "yearbuilt", "years_since_alter",
         "builtfar", "residfar", "lotfront", "lotdepth", "bldgfront", "bldgdepth", "proxcode", "bsmtcode", "bldgclass",
         "zonedist1", "histdist"]
REALTOR = ["r_beds", "r_full_baths", "r_half_baths", "log_r_sqft", "r_lot_sqft", "r_stories", "r_hoa_fee"]
COMPS = ["bldg_rel_24m", "bldg_n_24m", "cell_rel_12m", "cell_n_12m", "cell_rel_36m", "cell_n_36m"]
PRIOR = ["prev_rel", "months_since_prev"]
ALL = BASE + PLUTO + REALTOR + COMPS + PRIOR
ROLL = ["roll_log_sqft", "roll_share", "roll_share_rank", "roll_condo_units"]  # DOF rolls: unit size and share
ROLL_MV = ["roll_log_mv"]  # DOF rolls: dated market value
NEW = ALL + ROLL + ROLL_MV

LGB_PARAMS = dict(objective="regression", learning_rate=0.05, num_leaves=255, min_data_in_leaf=50,
                  feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
                  cat_smooth=20, verbose=-1, num_threads=12)


def to_lgb(df, cols, cats):
    X = df[cols].copy()
    for c in cols:
        if c in CATS:
            X[c] = pd.Categorical(X[c].fillna("NA").astype(str), categories=cats[c])
    return X


def fit_lgb(tr, cols, target="rel", rounds=1500, va=None, params=None):
    cats = {c: sorted(tr[c].fillna("NA").astype(str).unique()) for c in cols if c in CATS}
    p = {**LGB_PARAMS, **(params or {})}
    dtr = lgb.Dataset(to_lgb(tr, cols, cats), tr[target])
    m = lgb.train(p, dtr, num_boost_round=rounds)
    return lambda df: m.predict(to_lgb(df, cols, cats)), m


def metrics(y, pred):
    e = pred - y
    ape = np.abs(np.exp(e) - 1)
    return {"n": len(y), "MdAPE": np.median(ape), "within10": (ape < .1).mean(), "within20": (ape < .2).mean(),
            "RMSE_log": np.sqrt((e ** 2).mean()), "R2_log": 1 - (e ** 2).mean() / y.var()}


def score(te, pred_y, name, by_kind=False):
    """pred_y is predicted ln(price). Scored on clean test sales."""
    rows = []
    m = te.clean.values
    rows.append({"model": name, "segment": "all", **metrics(te.y.values[m], pred_y[m])})
    if by_kind:
        for k in ["sfr", "condo", "coop"]:
            mk = m & (te.kind.values == k)
            rows.append({"model": name, "segment": k, **metrics(te.y.values[mk], pred_y[mk])})
    return rows


def show(rows):
    df = pd.DataFrame(rows)
    fmt = {"MdAPE": "{:.1%}", "within10": "{:.1%}", "within20": "{:.1%}", "RMSE_log": "{:.3f}", "R2_log": "{:.3f}"}
    for c, f in fmt.items():
        df[c] = df[c].map(f.format)
    print(df.to_string(index=False), flush=True)
    return df
