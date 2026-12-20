from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from metro_names import cbsa_to_short
from paths import PANELS, raw

OUT = PANELS

LEVEL_FILE = {"zip": "Zip", "city": "City", "county": "County", "metro": "Metro"}
SERIES_FILE = {
    "sfr": "zhvi_uc_sfr_tier_0.33_0.67_sm_sa_month",
    "condo": "zhvi_uc_condo_tier_0.33_0.67_sm_sa_month",
    "all": "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month",
    "rent": "zori_uc_sfrcondomfr_sm_month",
}
META_COLS = ["RegionID", "SizeRank", "RegionName", "RegionType", "StateName", "State",
             "City", "Metro", "CountyName", "StateCodeFIPS", "MunicipalCodeFIPS"]
RET_WINDOWS = [1, 3, 6, 12, 24, 36]
HORIZONS = [3, 12]
START = "2003-03-31"
FILL_GAPS = 0


def load_zillow(level: str, series: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    f = raw("zillow") / f"{LEVEL_FILE[level]}_{SERIES_FILE[series]}.csv"
    df = pd.read_csv(f, dtype={"RegionName": str, "StateCodeFIPS": str, "MunicipalCodeFIPS": str})
    meta = df[[c for c in META_COLS if c in df.columns]].copy()
    vals = df.drop(columns=meta.columns).set_index(df["RegionID"]).T
    vals.index = pd.to_datetime(vals.index)
    vals = vals.astype("float64").where(lambda x: x > 0)
    return meta, np.log(vals)


def fill_gaps(lp: pd.DataFrame, limit: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    out = lp.interpolate(limit_area="inside")
    filled = out.notna() & lp.isna()
    for c in lp.columns[filled.any().to_numpy()]:
        m = filled[c].to_numpy()
        run_id = np.cumsum(~m)
        lens = pd.Series(m).groupby(run_id).transform("sum").to_numpy()
        too_long = m & (lens > limit)
        if too_long.any():
            out.loc[too_long, c] = np.nan
            filled.loc[too_long, c] = False
    return out, filled


def month_end_index(s: pd.Series) -> pd.Series:
    s.index = s.index.to_period("M").to_timestamp("M")
    return s


def load_fred() -> pd.DataFrame:
    def get(sid):
        s = pd.read_csv(raw("fred") / f"{sid}.csv", index_col=0, parse_dates=True).iloc[:, 0]
        s = pd.to_numeric(s, errors="coerce")
        return month_end_index(s.resample("MS").mean())

    m = pd.DataFrame({
        "mort30": get("MORTGAGE30US"),
        "dgs10": get("DGS10"),
        "cpi": get("CPIAUCSL"),
        "unrate": get("UNRATE"),
        "ppi_resid": get("WPUIP2311001"),
        "ppi_lumber": get("WPU081"),
        "us_permits": get("PERMIT"),
        "us_starts": get("HOUST"),
    })
    out = pd.DataFrame(index=m.index)
    out["mac_mort30"] = m["mort30"]
    out["mac_mort30_chg12"] = m["mort30"].diff(12)
    out["mac_term_spread"] = m["mort30"] - m["dgs10"]
    lag = m.shift(1)
    out["mac_cpi_yoy"] = np.log(lag["cpi"]).diff(12)
    out["mac_unrate"] = lag["unrate"]
    out["mac_unrate_chg12"] = lag["unrate"].diff(12)
    out["mac_ppi_resid_yoy"] = np.log(lag["ppi_resid"]).diff(12)
    out["mac_ppi_lumber_yoy"] = np.log(lag["ppi_lumber"]).diff(12)
    out["mac_us_permits_yoy"] = np.log(lag["us_permits"]).diff(12)
    out["mac_us_starts_yoy"] = np.log(lag["us_starts"]).diff(12)
    return out


def load_permits() -> pd.DataFrame:
    rows = []
    for f in sorted((raw("bps")).glob("co*a.txt")):
        df = pd.read_csv(f, skiprows=3, header=None, dtype=str)
        d = pd.DataFrame({
            "year": pd.to_numeric(df[0], errors="coerce"),
            "fips": df[1].str.strip().str.zfill(2) + df[2].str.strip().str.zfill(3),
            "u1": pd.to_numeric(df[7], errors="coerce"),
            "u2_4": pd.to_numeric(df[10], errors="coerce") + pd.to_numeric(df[13], errors="coerce"),
            "u5": pd.to_numeric(df[16], errors="coerce"),
        }).dropna(subset=["year"])
        rows.append(d)
    p = pd.concat(rows)
    p["year"] = p["year"].astype(int)
    p["utot"] = p[["u1", "u2_4", "u5"]].sum(axis=1)
    return p.groupby(["fips", "year"], as_index=False).sum(numeric_only=True)


def load_population() -> pd.DataFrame:
    frames = []
    spec = [("co-est00int-tot.csv", range(2000, 2010)),
            ("co-est2020-alldata.csv", range(2010, 2020)),
            ("co-est2025-alldata.csv", range(2020, 2026))]
    for fname, years in spec:
        df = pd.read_csv(raw("census_pop") / fname, dtype={"STATE": str, "COUNTY": str},
                         encoding="latin-1")
        df = df[df["SUMLEV"].astype(int) == 50]
        df["fips"] = df["STATE"].str.zfill(2) + df["COUNTY"].str.zfill(3)
        long = df.melt(id_vars="fips", value_vars=[f"POPESTIMATE{y}" for y in years],
                       var_name="year", value_name="pop")
        long["year"] = long["year"].str[-4:].astype(int)
        frames.append(long)
    return pd.concat(frames)


def county_supply_table() -> pd.DataFrame:
    p = load_permits().merge(load_population(), on=["fips", "year"], how="inner")
    p = p.sort_values(["fips", "year"])
    g = p.groupby("fips")
    for c in ["u1", "u2_4", "u5", "utot"]:
        p[f"{c}_3y"] = g[c].transform(lambda s: s.rolling(3, min_periods=3).sum())
    p["pop_lag1"] = g["pop"].shift(1)
    p["utot_lag1"] = g["utot"].shift(1)
    return p


def supply_features(sup: pd.DataFrame) -> pd.DataFrame:
    k = 1000.0 / sup["pop"]
    out = pd.DataFrame({
        "key": sup["key"], "data_year": sup["year"],
        "sup_permits_pc": sup["utot"] * k,
        "sup_permits_1u_pc": sup["u1"] * k,
        "sup_permits_5p_pc": sup["u5"] * k,
        "sup_permits_3y_pc": sup["utot_3y"] * k,
        "sup_permits_5p_share": sup["u5"] / sup["utot"].replace(0, np.nan),
        "sup_permits_growth": np.log1p(sup["utot"]) - np.log1p(sup["utot_lag1"]),
        "sup_pop_growth": np.log(sup["pop"] / sup["pop_lag1"]),
        "sup_log_pop": np.log(sup["pop"]),
    })
    return out


def aggregate_supply(cty: pd.DataFrame, key_map: pd.DataFrame) -> pd.DataFrame:
    m = cty.merge(key_map, on="fips")
    cols = ["u1", "u2_4", "u5", "utot", "u1_3y", "u2_4_3y", "u5_3y", "utot_3y",
            "pop", "pop_lag1", "utot_lag1"]
    return m.groupby(["key", "year"], as_index=False)[cols].sum(min_count=1)


def available_data_year(dates: pd.Series) -> pd.Series:
    return np.where(dates.dt.month >= 5, dates.dt.year - 1, dates.dt.year - 2)


def load_realtor(level: str) -> pd.DataFrame | None:
    fname = {"zip": "Zip", "county": "County", "metro": "Metro"}.get(level)
    if fname is None:
        return None
    key = {"zip": "postal_code", "county": "county_fips", "metro": "cbsa_title"}[level]
    usecols = ["month_date_yyyymm", key, "active_listing_count", "median_days_on_market",
               "new_listing_count", "price_reduced_share", "pending_listing_count",
               "median_listing_price_per_square_foot"]
    df = pd.read_csv(raw("realtor") / f"RDC_Inventory_Core_Metrics_{fname}_History.csv",
                     usecols=usecols, dtype={key: str}, low_memory=False)
    df = df[pd.to_numeric(df["month_date_yyyymm"], errors="coerce").notna()]
    df["date"] = pd.to_datetime(df["month_date_yyyymm"].astype(int).astype(str), format="%Y%m") \
        + pd.offsets.MonthEnd(0)
    if level == "zip":
        df[key] = df[key].str.zfill(5)
    elif level == "county":
        df[key] = df[key].str.zfill(5)
    else:
        df[key] = df[key].str.lower().str.strip()
    df = df.rename(columns={key: "rkey"}).sort_values(["rkey", "date"])
    num = ["active_listing_count", "median_days_on_market", "new_listing_count",
           "price_reduced_share", "pending_listing_count", "median_listing_price_per_square_foot"]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    g = df.groupby("rkey")
    out = pd.DataFrame({"rkey": df["rkey"], "date": df["date"]})
    out["lst_inventory_yoy"] = np.log1p(df["active_listing_count"]) - g["active_listing_count"].shift(12).pipe(np.log1p)
    out["lst_new_listings_yoy"] = np.log1p(df["new_listing_count"]) - g["new_listing_count"].shift(12).pipe(np.log1p)
    out["lst_dom"] = df["median_days_on_market"]
    out["lst_dom_yoy"] = df["median_days_on_market"] - g["median_days_on_market"].shift(12)
    out["lst_price_reduced_share"] = df["price_reduced_share"]
    out["lst_active_to_pending"] = df["active_listing_count"] / df["pending_listing_count"].replace(0, np.nan)
    ppsf = df["median_listing_price_per_square_foot"].where(lambda x: x > 0)
    out["lst_ppsf_yoy"] = np.log(ppsf) - np.log(ppsf.groupby(df["rkey"]).shift(12))
    out["date"] = out["date"] + pd.offsets.MonthEnd(1)
    return out.drop_duplicates(["rkey", "date"])


def series_features(lp: pd.DataFrame, s: str) -> dict[str, pd.DataFrame]:
    f = {}
    for k in RET_WINDOWS:
        f[f"{s}_r{k}"] = lp.diff(k)
    d1 = lp.diff(1)
    f[f"{s}_vol12"] = d1.rolling(12, min_periods=9).std()
    f[f"{s}_accel3"] = lp.diff(3) - lp.diff(3).shift(3)
    f[f"{s}_logp"] = lp
    f[f"{s}_from_peak36"] = lp - lp.rolling(36, min_periods=12).max()
    for h in HORIZONS:
        f[f"y_{s}_{h}m"] = lp.shift(-h) - lp
    return f


def stack(mats: dict[str, pd.DataFrame], dates: pd.DatetimeIndex) -> pd.DataFrame:
    cols = {}
    for name, m in mats.items():
        cols[name] = m.reindex(dates).stack(future_stack=True).astype("float32")
    df = pd.DataFrame(cols)
    df.index.names = ["date", "RegionID"]
    return df


def parent_momentum(level: str, lp_by_series: dict, parent_tag: str, dates) -> pd.DataFrame:
    mats = {}
    for s, lp in lp_by_series.items():
        mats[f"{parent_tag}_{s}_r3"] = lp.diff(3)
        mats[f"{parent_tag}_{s}_r12"] = lp.diff(12)
        mats[f"{parent_tag}_{s}_logp"] = lp
    return stack(mats, dates)


def build(level: str, keep_ids=None) -> pd.DataFrame:
    print(f"== building {level}" + (f" ({len(keep_ids):,} areas only)" if keep_ids is not None else ""))
    metas, lps = {}, {}
    for s in SERIES_FILE:
        metas[s], lps[s] = load_zillow(level, s)
        if keep_ids is not None:
            metas[s] = metas[s][metas[s]["RegionID"].isin(keep_ids)]
            lps[s] = lps[s][[c for c in lps[s].columns if c in keep_ids]]
    meta = pd.concat(metas.values()).drop_duplicates("RegionID").set_index("RegionID")
    filled = {}
    if FILL_GAPS:
        for s in lps:
            lps[s], filled[s] = fill_gaps(lps[s], FILL_GAPS)
            print(f"   {s}: filled {int(filled[s].to_numpy().sum()):,} missing months (gaps <= {FILL_GAPS})")
    if level == "metro":
        meta = meta[meta["RegionType"] == "msa"]
    all_dates = lps["all"].index
    q_dates = all_dates[all_dates >= START]

    mats = {}
    for s, lp in lps.items():
        lp = lp.reindex(all_dates)
        feats = series_features(lp, s)
        if s in filled:
            fm = filled[s].reindex(all_dates, fill_value=False)
            for k in feats:
                h = int(k.rsplit("_", 1)[1][:-1]) if k.startswith("y_") else 0
                feats[k] = feats[k].mask(fm.shift(-h, fill_value=False) if h else fm)
        mats.update({k: v.reindex(q_dates) for k, v in feats.items()})
    mats["x_rent_yield"] = np.log(12) + lps["rent"].reindex(q_dates) - lps["all"].reindex(q_dates)
    mats["x_condo_sfr_spread"] = lps["condo"].reindex(q_dates) - lps["sfr"].reindex(q_dates)
    for k, (a_, b_) in {"x_rent_yield": ("rent", "all"), "x_condo_sfr_spread": ("condo", "sfr")}.items():
        if a_ in filled:
            cols = mats[k].columns
            bad = (filled[a_].reindex(index=q_dates, columns=cols, fill_value=False).astype(bool).to_numpy()
                   | filled[b_].reindex(index=q_dates, columns=cols, fill_value=False).astype(bool).to_numpy())
            mats[k] = mats[k].mask(bad)
    del lps
    panel = stack(mats, q_dates)
    panel = panel[panel[["all_logp", "sfr_logp", "rent_logp", "condo_logp"]].notna().any(axis=1)]
    panel = panel.reset_index()
    panel = panel[panel["RegionID"].isin(meta.index)]
    print(f"   base rows {len(panel):,}")

    cmeta, _ = load_zillow("county", "all")
    cmeta["fips"] = cmeta["StateCodeFIPS"].str.zfill(2) + cmeta["MunicipalCodeFIPS"].str.zfill(3)
    county_key = cmeta.set_index(["RegionName", "State"])["fips"]
    m = meta.reset_index()
    if "State" not in m.columns:
        m["State"] = m["StateName"]
    if level in ("zip", "city"):
        m["fips"] = [county_key.get((c, st)) for c, st in zip(m["CountyName"], m["State"])]
    elif level == "county":
        m["fips"] = m["StateCodeFIPS"].str.zfill(2) + m["MunicipalCodeFIPS"].str.zfill(3)
    else:
        m["fips"] = None
    full = pd.concat([cmeta["Metro"], m["Metro"]]) if "Metro" in m.columns else cmeta["Metro"]
    to_short = cbsa_to_short(full, load_zillow("metro", "all")[0]["RegionName"])
    if level == "metro":
        to_full = {}
        for f, s in to_short.items():
            to_full.setdefault(s, f)
        m["metro_name"] = m["RegionName"]
        m["metro_cbsa"] = m["RegionName"].map(to_full)
    else:
        m["metro_cbsa"] = m.get("Metro")
        m["metro_name"] = m["metro_cbsa"].map(to_short)
    keep = ["RegionID", "RegionName", "State", "SizeRank", "fips", "metro_name", "metro_cbsa"]
    panel = panel.merge(m[keep], on="RegionID", how="left")
    panel["level"] = level
    panel["log_size_rank"] = np.log1p(panel["SizeRank"].astype(float))

    mm, mlps = {}, {}
    for s in SERIES_FILE:
        mm[s], mlps[s] = load_zillow("metro", s)
    mmeta = mm["all"].set_index("RegionID")
    us_id = mmeta.index[mmeta["RegionType"] == "country"][0]
    nat = parent_momentum("metro", {s: v[[us_id]] for s, v in mlps.items() if us_id in v},
                          "us", q_dates).reset_index().drop(columns="RegionID")
    panel = panel.merge(nat, on="date", how="left")
    if level != "metro":
        par = parent_momentum("metro", mlps, "met", q_dates).reset_index()
        par = par.merge(mmeta[["RegionName"]].rename(columns={"RegionName": "metro_name"}),
                        left_on="RegionID", right_index=True).drop(columns="RegionID")
        panel = panel.merge(par, on=["date", "metro_name"], how="left")
        for s in ["all", "sfr", "condo", "rent"]:
            panel[f"rel_{s}_vs_metro"] = panel[f"{s}_logp"] - panel[f"met_{s}_logp"]
    for s in ["all", "sfr", "condo", "rent"]:
        panel[f"rel_{s}_vs_us"] = panel[f"{s}_logp"] - panel[f"us_{s}_logp"]
    if level == "zip":
        cm, clps = {}, {}
        for s in ["all", "rent"]:
            cm[s], clps[s] = load_zillow("county", s)
        cpar = parent_momentum("county", clps, "cty", q_dates).reset_index()
        cmap = cm["all"].assign(fips=lambda d: d["StateCodeFIPS"].str.zfill(2) + d["MunicipalCodeFIPS"].str.zfill(3))
        cpar = cpar.merge(cmap[["RegionID", "fips"]], on="RegionID").drop(columns="RegionID")
        panel = panel.merge(cpar.drop_duplicates(["date", "fips"]), on=["date", "fips"], how="left")

    cty = county_supply_table()
    if level == "metro":
        km = cmeta[["fips", "Metro"]].dropna().rename(columns={"Metro": "key"})
        sup = supply_features(aggregate_supply(cty, km))
        panel["sup_key"] = panel["metro_cbsa"]
    else:
        sup = supply_features(cty.rename(columns={"fips": "key"}))
        panel["sup_key"] = panel["fips"]
    panel["data_year"] = available_data_year(panel["date"])
    panel = panel.merge(sup.rename(columns={"key": "sup_key"}), on=["sup_key", "data_year"], how="left")
    if level in ("zip", "city"):
        km = cmeta[["fips", "Metro"]].dropna().rename(columns={"Metro": "key"})
        msup = supply_features(aggregate_supply(cty, km))
        msup = msup[["key", "data_year", "sup_permits_pc", "sup_permits_5p_pc", "sup_permits_3y_pc",
                     "sup_pop_growth"]].rename(columns=lambda c: c.replace("sup_", "msup_"))
        panel = panel.merge(msup.rename(columns={"key": "metro_cbsa"}), on=["metro_cbsa", "data_year"], how="left")
    panel = panel.drop(columns=["sup_key", "data_year"])

    rl_level = {"zip": "zip", "city": "county", "county": "county", "metro": "metro"}[level]
    rl = load_realtor(rl_level)
    if rl is not None:
        if level == "zip":
            panel["rkey"] = panel["RegionName"].str.zfill(5)
        elif level in ("county", "city"):
            panel["rkey"] = panel["fips"]
        else:
            panel["rkey"] = panel["RegionName"].str.lower().str.strip()
        panel = panel.merge(rl, on=["rkey", "date"], how="left").drop(columns="rkey")
        print(f"   listings coverage {panel['lst_dom'].notna().mean():.1%} of rows")

    panel = panel.merge(load_fred(), left_on="date", right_index=True, how="left")
    panel["month"] = panel["date"].dt.month
    panel["State"] = panel["State"].astype("category")

    num = panel.select_dtypes("number").columns
    panel[num] = panel[num].replace([np.inf, -np.inf], np.nan)
    f32 = panel.select_dtypes("float64").columns
    panel[f32] = panel[f32].astype("float32")
    print(f"   final rows {len(panel):,}, cols {panel.shape[1]}")
    return panel


def build_parts(name: str, ids, n: int = 4, level: str = "zip"):
    ids = sorted(ids)
    (OUT / f"panel_{name}").mkdir(parents=True, exist_ok=True)
    for k in range(n):
        f = OUT / f"panel_{name}" / f"part_{k}.parquet"
        if f.exists():
            print(f"   part {k} exists, skipped")
            continue
        p = build(level, keep_ids=set(ids[k::n]))
        p.to_parquet(f, index=False)
        del p


def main(levels):
    global START
    OUT.mkdir(parents=True, exist_ok=True)
    for lv in levels or ["metro", "county"]:
        if lv == "zip_all":
            START = "2000-03-31"
            ids = set()
            for f in SERIES_FILE.values():
                ids |= set(pd.read_csv(raw("zillow") / f"Zip_{f}.csv", usecols=["RegionID"])["RegionID"])
            build_parts(lv, ids)
            continue
        elif lv == "zip_all_raw":
            START = "2000-03-31"
            ids = set()
            for f in SERIES_FILE.values():
                ids |= set(pd.read_csv(raw("zillow") / f"Zip_{f}.csv", usecols=["RegionID"])["RegionID"])
            SERIES_FILE["all"] = "zhvi_uc_sfrcondo_tier_0.33_0.67_month"
            build_parts(lv, ids)
            SERIES_FILE["all"] = "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month"
            continue
        elif lv == "city_all":
            START = "2000-03-31"
            ids = set()
            for f in SERIES_FILE.values():
                ids |= set(pd.read_csv(raw("zillow") / f"City_{f}.csv", usecols=["RegionID"])["RegionID"])
            build_parts(lv, ids, level="city")
            continue
        elif lv in ("metro", "county"):
            p = build(lv)
        else:
            raise SystemExit(f"unknown level {lv}; choose from metro county zip_all zip_all_raw city_all")
        p.to_parquet(OUT / f"panel_{lv}.parquet", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
