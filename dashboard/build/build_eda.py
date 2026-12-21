import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import sources as S

PROC = S.PANELS
LEVELS = {"zip": "Zip", "county": "County", "metro": "Metro"}
LNAME = {"zip": "zip", "county": "county", "metro": "metro"}
TYPES = {"all": "Zillow_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month", "sfr": "zhvi_uc_sfr_tier_0.33_0.67_sm_sa_month",
         "condo": "zhvi_uc_condo_tier_0.33_0.67_sm_sa_month", "rent": "zori_uc_sfrcondomfr_sm_month",
         "raw": "zhvi_uc_sfrcondo_tier_0.33_0.67_month"}
TYPES["all"] = "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month"
TNAME = {"all": "all homes", "sfr": "single-family", "condo": "condos", "rent": "rent", "raw": "all homes, unsmoothed"}
V = {}


def r4(x):
    if x is None:
        return None
    a = np.asarray(x, dtype="float64")
    if a.ndim == 0:
        v = float(a)
        return None if not np.isfinite(v) else float(f"{v:.4g}")
    return [None if not np.isfinite(v) else float(f"{v:.4g}") for v in a.ravel()]


def stats(x, unit=""):
    a = np.asarray(x, dtype="float64").ravel()
    a = a[np.isfinite(a)]
    if not len(a):
        return None
    return {"p10": r4(np.percentile(a, 10)), "p50": r4(np.median(a)), "p90": r4(np.percentile(a, 90)), "n": int(len(a)), "unit": unit}


def put(ds, view, lv, tp, v):
    V[f"{ds}|{view}|{lv}|{tp}"] = v


def wide(level, tp):
    f = S.raw("zillow") / f"{LEVELS[level]}_{TYPES[tp]}.csv"
    if not f.exists():
        return None
    d = pd.read_csv(f, dtype={"RegionName": str})
    m = d[[c for c in d.columns if re.match(r"\d{4}-\d\d-\d\d", c)]].astype("float64")
    m.columns = pd.to_datetime(m.columns).to_period("M")
    m.index = d["RegionName"].str.zfill(5) if level == "zip" else d["RegionID"].astype(str)
    return m.copy()


def months(idx):
    return [str(p) for p in idx]


def band(t, rows, names_unit):
    return {"t": t, "series": rows}


def hist(values, bins=50, lo=None, hi=None, log=False):
    a = np.asarray(values, dtype="float64")
    a = a[np.isfinite(a)]
    if log:
        a = np.log10(a[a > 0])
    lo = np.percentile(a, 0.5) if lo is None else lo
    hi = np.percentile(a, 99.5) if hi is None else hi
    c, e = np.histogram(a.clip(lo, hi), bins=bins, range=(lo, hi))
    return {"edges": r4(e), "counts": c.tolist(), "log10": log}


def qrow(m, name, scale=1.0, min_n=20):
    a = m.to_numpy() * scale
    n = np.isfinite(a).sum(axis=0)
    with np.errstate(all="ignore"):
        q = np.nanpercentile(a, [10, 50, 90], axis=0)
    q[:, n < min_n] = np.nan
    return {"name": name, "q10": r4(q[0]), "q50": r4(q[1]), "q90": r4(q[2])}


money = lambda v: f"${v / 1e6:.2f}M" if v >= 1e6 else f"${v / 1e3:.0f}k"


print("zillow", flush=True)
ZW = {}
for lv in LEVELS:
    for tp in TYPES:
        m = wide(lv, tp)
        if m is None:
            continue
        ZW[(lv, tp)] = m
        L, T = LNAME[lv], TNAME[tp]
        last = m.iloc[:, -1].dropna()
        unit = "$ / month" if tp == "rent" else "$"
        st = stats(last, unit)
        put("zillow", "values", lv, tp, {
            "title": f"Typical {'rent' if tp == 'rent' else 'home value'} by {L}, {m.columns[-1].strftime('%B %Y')} ({len(last):,} {L}s)",
            "kind": "hist", "data": hist(last, 60, log=True), "x": unit, "y": f"{L}s", "stats": st, "fmt": "money",
            "note": f"Half of {L}s sit below {money(st['p50'])}{' a month' if tp == 'rent' else ''}; the top tenth is above "
                    f"{money(st['p90'])}, {st['p90'] / st['p10']:.1f} times the bottom tenth ({money(st['p10'])}). The spread is why values are modelled in logs."})
        ch = np.log(m).diff(12, axis=1) * 100
        ch = ch.loc[:, ch.columns >= pd.Period("2001-01", "M")]
        row = qrow(ch, f"{T}: median {L} (band: middle 80%)")
        st = stats(ch.iloc[:, -1], "% over 12 months")
        q50 = np.array([np.nan if v is None else v for v in row["q50"]])
        tmin, tmax = ch.columns[np.nanargmin(q50)], ch.columns[np.nanargmax(q50)]
        put("zillow", "changes", lv, tp, {
            "title": f"12-month change across {L}s, {T} (%)", "kind": "band", "data": {"t": months(ch.columns), "series": [row]},
            "y": "% over 12 months", "stats": st, "zero": True,
            "note": f"The median {L} peaked at {np.nanmax(q50):+.1f}% ({tmax.strftime('%b %Y')}) and bottomed at {np.nanmin(q50):+.1f}% "
                    f"({tmin.strftime('%b %Y')}). The moving middle line is the national part of the forecast; the band, how far {L}s differ in the same month, is the local part."})
        cnt = m.notna().sum()
        put("zillow", "coverage", lv, tp, {
            "title": f"{L.capitalize()}s with a value, by month, {T}", "kind": "lines",
            "data": {"t": months(m.columns), "series": [{"name": f"{L}s with a value", "v": cnt.tolist()}]}, "y": f"{L}s",
            "stats": stats(m.notna().sum(axis=1).replace(0, np.nan), "months per area"),
            "note": f"{int(cnt.iloc[0]):,} {L}s in {m.columns[0].strftime('%b %Y')}, {int(cnt.iloc[-1]):,} in {m.columns[-1].strftime('%b %Y')}; "
                    f"{m.notna().to_numpy().mean():.0%} of the {L} x month cells have a value. Late starts are why the main model uses every {L}, not only unbroken ones."
                    + (" Rents start in 2015 and cover far fewer areas." if tp == "rent" else "")})

print("realtor", flush=True)
RCOL = {"zip": "postal_code", "county": "county_fips", "metro": "cbsa_code"}
RM = [("median_days_on_market", "Median days on market", "days", 1), ("price_reduced_share", "Share of listings with a price cut", "%", 100),
      ("active_listing_count", "Active listings", "listings", 1), ("median_listing_price", "Median list price", "$", 1)]
RL = {}
for lv, col in RCOL.items():
    f = S.raw("realtor") / f"RDC_Inventory_Core_Metrics_{LEVELS[lv]}_History.csv"
    d = pd.read_csv(f, usecols=["month_date_yyyymm", col] + [c for c, *_ in RM], dtype={col: str}, low_memory=False)
    d = d[pd.to_numeric(d["month_date_yyyymm"], errors="coerce").notna()]
    d["m"] = pd.PeriodIndex(d["month_date_yyyymm"].astype(int).astype(str), freq="M")
    RL[lv] = d
    L = LNAME[lv]
    for c, name, unit, sc in RM:
        w = d.pivot_table(index=col, columns="m", values=c, aggfunc="first") * sc
        row = qrow(w, f"median {L} (band: middle 80%)")
        q50 = pd.Series([np.nan if v is None else v for v in row["q50"]], index=w.columns)
        st = stats(w.iloc[:, -1], unit)
        lo, hi = q50.idxmin(), q50.idxmax()
        put("realtor", c, lv, "all", {
            "title": f"Realtor.com: {name.lower()}, across {L}s", "kind": "band", "data": {"t": months(w.columns), "series": [row]},
            "y": unit, "stats": st, "fmt": "money" if unit == "$" else None,
            "note": f"The median {L} ranged from {q50.min():,.3g} ({lo.strftime('%b %Y')}) to {q50.max():,.3g} {unit} ({hi.strftime('%b %Y')}). "
                    + ("Homes sold fastest and with the fewest price cuts in 2021, at the peak of the boom; listings only start in July 2016."
                       if c in ("median_days_on_market", "price_reduced_share") else "Listings only start in July 2016, so earlier rows have these features blank.")})

print("fred", flush=True)
fr = {}
for sid in ["MORTGAGE30US", "DGS10", "CPIAUCSL", "UNRATE", "WPU081", "PERMIT", "HOUST", "WPUIP2311001"]:
    s = pd.read_csv(S.raw("fred") / f"{sid}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    fr[sid] = pd.to_numeric(s, errors="coerce")
mon = pd.DataFrame({k: v.resample("MS").mean() for k, v in fr.items()})
mon = mon[mon.index >= "2000-01-01"]
FP = [("mortgage", "30-year mortgage rate (%)", mon["MORTGAGE30US"], "%", "The mortgage rate matters most for housing: from {lo:.1f}% ({lot}) to {hi:.1f}% ({hit}); prices stopped rising when it passed 7% in 2023."),
      ("treasury", "10-year Treasury yield (%)", mon["DGS10"], "%", "The 10-year yield sets the floor for mortgage rates; the gap between the two is a model input (mac_term_spread)."),
      ("cpi", "Inflation, CPI (% a year)", 100 * np.log(mon["CPIAUCSL"]).diff(12), "% a year", "Inflation peaked at {hi:.1f}% ({hit}), which pushed the Federal Reserve to raise rates in 2022."),
      ("unrate", "Unemployment rate (%)", mon["UNRATE"], "%", "Unemployment jumped to {hi:.1f}% in {hit}; house prices kept rising anyway, so it is a weak signal on its own."),
      ("lumber", "Lumber prices (% a year)", 100 * np.log(mon["WPU081"]).diff(12), "% a year", "Lumber prices swing far more than house prices: {lo:+.0f}% to {hi:+.0f}% a year."),
      ("permits", "US building permits (thousands, annual rate)", mon["PERMIT"], "thousands", "Permits fell from {hi:,.0f}k ({hit}) to {lo:,.0f}k ({lot}) after the 2006 peak and have not fully recovered.")]
for k, name, s, unit, note in FP:
    s = s.dropna()
    put("fred", k, "us", "all", {"title": f"FRED: {name}, monthly averages", "kind": "lines",
                                 "data": {"t": [d.strftime("%Y-%m") for d in s.index], "series": [{"name": name, "v": r4(s.values)}]},
                                 "y": unit, "stats": stats(s.values, unit), "zero": unit.startswith("% a"),
                                 "note": note.format(lo=s.min(), hi=s.max(), lot=s.idxmin().strftime("%b %Y"), hit=s.idxmax().strftime("%b %Y"))})

print("permits", flush=True)
bp = []
for f in sorted(S.raw("bps").glob("co*a.txt")):
    d = pd.read_csv(f, skiprows=3, header=None, dtype=str)[[0, 1, 2, 5, 7, 10, 13, 16]]
    d.columns = ["year", "state_fips", "county_fips", "county", "units_1", "units_2", "units_3_4", "units_5plus"]
    bp.append(d)
bp = pd.concat(bp)
for c in ["units_1", "units_2", "units_3_4", "units_5plus"]:
    bp[c] = pd.to_numeric(bp[c], errors="coerce")
bp["year"] = bp["year"].astype(int)
tot = bp.groupby("year")[["units_1", "units_5plus"]].sum() / 1000
pk = tot["units_1"].idxmax()
pop = pd.read_csv(S.raw("census_pop") / "co-est2025-alldata.csv", encoding="latin-1", dtype={"STATE": str, "COUNTY": str})
pop = pop[pop.SUMLEV == 50]
pop["fips"] = pop["STATE"] + pop["COUNTY"]
b24 = bp[bp.year == 2024].assign(fips=lambda x: x.state_fips + x.county_fips)
b24 = b24.assign(units=b24[["units_1", "units_2", "units_3_4", "units_5plus"]].sum(axis=1)).merge(pop[["fips", "POPESTIMATE2024"]], on="fips")
pc = 1000 * b24["units"] / b24["POPESTIMATE2024"]
put("permits", "by_year", "county", "all", {
    "title": "New homes permitted per year, all counties (thousands)", "kind": "lines",
    "data": {"t": tot.index.tolist(), "series": [{"name": "single-unit homes", "v": r4(tot["units_1"].values)},
                                                 {"name": "units in 5+ unit buildings", "v": r4(tot["units_5plus"].values)}]},
    "y": "thousands", "stats": stats(pc, "homes per 1,000 people, 2024"),
    "note": f"Single-family permits peaked in {pk} ({tot['units_1'].max():,.0f}k), fell by three quarters by 2009 and are still about "
            f"{tot['units_1'].iloc[-1] / tot['units_1'].max():.0%} of the peak. Apartment units recovered faster. The stats are 2024 permits per 1,000 residents by county."})
put("permits", "per_1000", "county", "all", {
    "title": "Homes permitted per 1,000 residents, 2024, by county", "kind": "hist", "data": hist(pc, 50, 0, np.percentile(pc, 99)),
    "x": "homes per 1,000 people", "y": "counties", "stats": stats(pc, "per 1,000 people"),
    "note": f"The typical county permitted {np.median(pc):.1f} homes per 1,000 people; the fastest-building tenth, over {np.percentile(pc, 90):.1f}. The model uses this as new supply, from May of the next year."})
g25 = np.log(pop["POPESTIMATE2025"] / pop["POPESTIMATE2020"]) * 100
put("population", "growth", "county", "all", {
    "title": f"County population growth 2020-2025, % ({len(pop):,} counties)", "kind": "hist", "data": hist(g25, 60, -15, 25),
    "x": "% growth 2020-2025", "y": "counties", "stats": stats(g25, "% 2020-2025"), "zero": True,
    "note": f"{(g25 < 0).mean():.0%} of counties lost people over 2020-2025; the median grew {np.median(g25):+.1f}%. The model turns this into population growth and permits per person."})

print("acs", flush=True)


def acs(prefix, kind):
    out = []
    for f in sorted(S.raw("acs").glob(f"{prefix}_{kind}_*.csv")):
        d = pd.read_csv(f, dtype=str)
        d["vintage"] = int(f.stem.rsplit("_", 1)[1])
        out.append(d)
    return pd.concat(out)


for lv, kind in [("zip", "zcta"), ("county", "county")]:
    a = acs("acs5", kind)
    la = a[a.vintage == a.vintage.max()]
    num = la[["med_income", "med_rent", "med_value"]].apply(pd.to_numeric, errors="coerce").where(lambda x: x > 0)
    L = LNAME[lv]
    for col, name, unit in [("med_income", "Median household income", "$"), ("med_rent", "Median rent", "$ / month"), ("med_value", "Median home value", "$")]:
        v = num[col].dropna()
        st = stats(v, unit)
        put("acs", col, lv, "all", {
            "title": f"ACS 5-year {a.vintage.max()}: {name.lower()}, by {L} ({len(v):,} {L}s)", "kind": "hist",
            "data": hist(v, 50, 0, np.percentile(v, 99)), "x": unit, "y": f"{L}s", "stats": st, "fmt": "money",
            "note": f"The median {L} reports {money(st['p50'])}{' a month' if 'month' in unit else ''}; the middle 80% runs from {money(st['p10'])} to {money(st['p90'])}. "
                    "Code -666666666 (no estimate) is treated as missing; it only appears for small zips."})
    h = acs("acs5hh", kind)
    h["avg_hh_size"] = pd.to_numeric(h["avg_hh_size"], errors="coerce")
    h["alone"] = 100 * pd.to_numeric(h["alone_hh"], errors="coerce") / pd.to_numeric(h["households"], errors="coerce")
    t = h.groupby("vintage")[["avg_hh_size", "alone"]].median()
    for col, name, unit in [("avg_hh_size", "people per household", "people"), ("alone", "% of households living alone", "%")]:
        put("households", col, lv, "all", {
            "title": f"Median {L}: {name}, by survey year", "kind": "lines",
            "data": {"t": t.index.tolist(), "series": [{"name": name, "v": r4(t[col].values)}]}, "y": unit,
            "stats": stats(h.loc[h.vintage == h.vintage.max(), col], unit),
            "note": f"From {t[col].iloc[0]:.2f} to {t[col].iloc[-1]:.2f} {unit} ({t.index[0]}-{t.index[-1]}). Households are getting smaller everywhere; "
                    "household makeup was tested as a feature but did not improve the forecasts."})

print("schools", flush=True)
sc = pd.read_csv(S.raw("seda") / "seda_county_annual_cs_6.0.csv", usecols=["sedacounty", "year", "subgroup", "cs_mn_avg_eb"])
sa = sc[(sc.subgroup == "all") & (sc.year == sc.year.max())]["cs_mn_avg_eb"].dropna()
put("schools", "county", "county", "all", {
    "title": f"County test scores, {sc.year.max()} (standard deviations from the US mean)", "kind": "hist", "data": hist(sa, 50),
    "x": "SD from the national average", "y": "counties", "stats": stats(sa, "SD"), "zero": True,
    "note": f"0 is the national average; the middle 80% of counties runs from {np.percentile(sa, 10):+.2f} to {np.percentile(sa, 90):+.2f}. Scores stop in 2019, so they are used as a slow-moving trait."})
sd = pd.read_csv(S.raw("seda") / "seda_geodist_pool_cs_6.0.csv", usecols=["subgroup", "cs_mn_avg_ol"])
sd = sd[sd.subgroup == "all"]["cs_mn_avg_ol"].dropna()
put("schools", "zip", "zip", "all", {
    "title": f"School district scores, 2009-2019 pooled ({len(sd):,} districts; mapped to zips)", "kind": "hist", "data": hist(sd, 60),
    "x": "SD from the national average", "y": "districts", "stats": stats(sd, "SD"), "zero": True,
    "note": "District scores are pooled over 2009-2019, so they are only used from 2020 on, when all of those results had been published."})

put("overview", "coverage", "all", "all", {
    "title": "Years each dataset covers", "kind": "ranges",
    "data": {"rows": [["Zillow home values and rents", 2000.2, 2026.8], ["Realtor.com listings", 2016.5, 2026.8], ["FRED national macro", 1995, 2026.8],
                      ["Building permits", 2000, 2025.9], ["Population estimates", 2000, 2025.9], ["American Community Survey", 2009, 2024.9],
                      ["School test scores (SEDA)", 2009, 2019.9], ["HUD county-zip crosswalk", 2025.25, 2025.5]], "from": 1995, "to": 2027},
    "stats": None, "note": "The main model's table starts in March 2000. Sources that start later (listings in 2016, the census in 2009) leave earlier rows blank; the model works with the gaps."})

print("panel", flush=True)
import ast
_tw = next(c / "train_walkforward_monthly.py" for c in S.CODE if (c / "train_walkforward_monthly.py").exists())
_src = _tw.read_text(encoding="utf-8")
_keep = [n for n in ast.parse(_src).body if (isinstance(n, ast.FunctionDef) and n.name in ("add_extras", "_census"))
         or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_CENSUS" for t in n.targets))]
_ns = {"np": np, "pd": pd, "Path": Path, "PROC": S.TABLES}
try:
    exec(compile(ast.Module(body=_keep, type_ignores=[]), "add_extras", "exec"), _ns)
    add_extras = _ns["add_extras"]
except Exception as e:
    print("no add_extras:", e)
    add_extras = None
IDS = {"date", "RegionID", "RegionName", "State", "SizeRank", "fips", "metro_name", "metro_cbsa", "level", "log_size_rank", "month", "CountyName", "Metro", "City"}


def group(c):
    if c.startswith("y_"):
        return "targets (future)"
    for p, g in [("us_", "national trend"), ("met_", "metro trend"), ("cty_", "county trend"), ("rel_", "level vs metro / US"),
                 ("msup_", "supply (metro)"), ("sup_", "supply (county)"), ("lst_", "listings"), ("mac_", "macro"),
                 ("x_", "value ratios"), ("acs_", "census (ACS)"), ("hh_", "households (ACS)"), ("sch_", "schools")]:
        if c.startswith(p):
            return g
    if re.match(r"(sfr|condo|all|rent)_", c):
        return "own price trend"
    return "other"


ORDER = ["own price trend", "value ratios", "national trend", "metro trend", "county trend", "level vs metro / US", "supply (county)",
         "supply (metro)", "listings", "macro", "census (ACS)", "households (ACS)", "schools", "targets (future)"]
rng = np.random.default_rng(0)
PANELS = {"zip": sorted((PROC / "panel_zip_all").glob("part_*.parquet")), "county": [PROC / "panel_county.parquet"], "metro": [PROC / "panel_metro.parquet"]}
for lv, parts in PANELS.items():
    L = LNAME[lv]
    per, per_y, samp, myear, ryear = [], {t: [] for t in ("all", "sfr", "condo", "rent")}, [], [], []
    for p in parts:
        d = pd.read_parquet(p)
        cols = list(d.columns)
        per.append(d.groupby("date")["RegionID"].nunique())
        for t in per_y:
            if f"y_{t}_12m" in d:
                per_y[t].append(d[d[f"y_{t}_12m"].notna()].groupby("date").size())
        yr = d["date"].dt.year
        myear.append(d.isna().groupby(yr).sum())
        ryear.append(yr.value_counts())
        frac = 50 if lv == "zip" else 10
        samp.append(d.iloc[rng.choice(len(d), len(d) // frac, replace=False)])
        del d
        print(" ", lv, p.name, flush=True)
    per = pd.concat(per, axis=1).sum(axis=1)
    samp = pd.concat(samp, ignore_index=True)
    myear, ryear = sum(myear), sum(ryear).sort_index()
    if add_extras is not None and lv in ("zip", "county"):
        try:
            samp = add_extras(samp, "zip_all" if lv == "zip" else "county", ["schools", "acs", "hh"])
        except Exception as e:
            print("extras failed", lv, e)
    extra = [c for c in samp.columns if c not in cols]
    t_ = [d.strftime("%Y-%m") for d in per.index]
    ser = [{"name": f"{L}s with a row", "v": per.tolist()}]
    for t in ("all", "sfr", "condo", "rent"):
        if per_y[t]:
            s = pd.concat(per_y[t], axis=1).sum(axis=1).reindex(per.index)
            ser.append({"name": f"rows with a known 12-month outcome, {TNAME[t]}", "v": r4(s.values)})
    put("panel", "rows", lv, "all", {
        "title": f"Rows per month in the {L} training table", "kind": "lines", "data": {"t": t_, "series": ser}, "y": "rows",
        "stats": stats(per.values, f"{L}s per month"),
        "note": f"{int(per.sum()):,} rows ({L} x month), {int(per.iloc[0]):,} {L}s in {t_[0]} and {int(per.iloc[-1]):,} in {t_[-1]}. "
                "The last 12 months have no known outcome yet: they can be forecast but not scored."})
    g = pd.Series({c: group(c) for c in cols + extra if c not in IDS})
    my = (myear.T / ryear).T
    if extra:
        my = pd.concat([my, samp.groupby(samp["date"].dt.year)[extra].apply(lambda x: x.isna().mean())], axis=1)
    rows = [k for k in ORDER if (g == k).any()]
    hm = [[r4(my[g[g == k].index.intersection(my.columns)].mean(axis=1).values)] for k in rows]
    put("panel", "missing", lv, "all", {
        "title": f"Share of values missing, by feature group and year ({L} table)", "kind": "heat",
        "data": {"rows": rows, "cols": [int(y) for y in my.index], "v": [h[0] for h in hm]},
        "stats": stats(np.concatenate([np.array([np.nan if v is None else v for v in h[0]]) for h in hm]) * 100, "% missing"),
        "note": "Listings are blank before mid-2016, the census before 2011 and the school scores before 2009; the targets are blank in the last year. "
                "Missing values are kept: the tree models learn what a gap means."})
    for t in ("all", "sfr", "condo", "rent"):
        yc, xc = f"y_{t}_12m", f"{t}_r12"
        if yc not in samp:
            continue
        s2 = samp.dropna(subset=[yc])
        if len(s2) < 500:
            continue
        y = 100 * s2[yc]
        T = TNAME[t]
        put("panel", "target_hist", lv, t, {
            "title": f"Target: next 12 months' change, {T}, {L} rows (%)", "kind": "hist", "data": hist(y, 80, -40, 40),
            "x": "% over the next 12 months", "y": "rows (sample)", "stats": stats(y, "%"), "zero": True,
            "note": f"Most rows rise: the median is {np.median(y):+.1f}% and {(y < 0).mean():.0%} of rows fall. The long left tail is the 2007-2011 crash."})
        ty = s2.groupby(s2["date"].dt.year)[yc].quantile([.1, .25, .5, .75, .9]).unstack() * 100
        put("panel", "target_year", lv, t, {
            "title": f"Target by the year the forecast is made, {T} (%)", "kind": "band",
            "data": {"t": ty.index.tolist(), "series": [{"name": "median row (band: middle 80%)", "q10": r4(ty[0.1].values), "q50": r4(ty[0.5].values), "q90": r4(ty[0.9].values)}]},
            "y": "% over the next 12 months", "stats": stats(y, "%"), "zero": True,
            "note": f"The median year ranges from {ty[0.5].min():+.1f}% ({ty[0.5].idxmin()}) to {ty[0.5].max():+.1f}% ({ty[0.5].idxmax()}). "
                    "Whole years move together: that shared move is the national part, and it is the hard part to forecast."})
        num = [c for c in s2.columns if c not in IDS and not c.startswith("y_") and pd.api.types.is_numeric_dtype(s2[c])]
        corr = s2[num].rank().corrwith(s2[yc].rank()).dropna()
        top = corr.reindex(corr.abs().sort_values(ascending=False).index).head(20)
        put("panel", "corr", lv, t, {
            "title": f"The 20 features most correlated with the target, {T} (Spearman)", "kind": "hbar",
            "data": {"labels": top.index.tolist(), "v": r4(top.values)}, "x": "correlation with the target", "stats": stats(corr.abs().values, "|correlation|"),
            "note": f"The strongest is {top.index[0]} ({top.iloc[0]:+.2f}). Recent price trends and the national trend line up best; no single feature explains much on its own."})
        if xc in s2:
            ok = s2[[xc, yc]].dropna()
            x, yy = (100 * ok[xc]).clip(-30, 40), (100 * ok[yc]).clip(-30, 40)
            H, xe, ye = np.histogram2d(x, yy, bins=50, range=[[-30, 40], [-30, 40]])
            rho = float(np.corrcoef(x, yy)[0, 1])
            put("panel", "momentum", lv, t, {
                "title": f"Momentum: last year vs next year, {T} (%)", "kind": "density",
                "data": {"edges": r4(xe), "counts": H.T.astype(int).tolist()}, "x": "last 12 months' change (%)", "y": "next 12 months' change (%)",
                "stats": stats(yy - x, "next minus last, points"),
                "note": f"Correlation {rho:.2f}: rises tend to continue, but the cloud sits below the diagonal at the top, so momentum over-shoots turns (2022-23)."})
    del samp

print("price sources", flush=True)
for lv in LEVELS:
    if (lv, "raw") not in ZW:
        continue
    L = LNAME[lv]
    sm, uc = ZW[(lv, "all")], ZW[(lv, "raw")]
    common = sm.index.intersection(uc.index)
    ls, lu = np.log(sm.loc[common]), np.log(uc.loc[common, sm.columns.intersection(uc.columns)])
    ls = ls[lu.columns]
    r1s, r1u = ls.diff(axis=1), lu.diff(axis=1)
    cal = []
    for r1 in (r1s, r1u):
        x = r1.mean().dropna()
        span = f"{x.index.min().strftime('%b %Y')} - {x.index.max().strftime('%b %Y')}"
        cal.append(x.groupby(x.index.month).mean() * 100)
    put("sources", "seasonality", lv, "all", {
        "title": f"Seasonality: average monthly change, {span} ({L}s, %)", "kind": "groupbars",
        "data": {"labels": list("JFMAMJJASOND"), "series": [{"name": "published (seasonally adjusted)", "v": r4(cal[0].values)},
                                                         {"name": "unsmoothed (not adjusted)", "v": r4(cal[1].values)}]},
        "y": "% per month", "stats": stats(cal[1].values, "% per month, unsmoothed"),
        "note": f"Unsmoothed values swing {cal[1].max() - cal[1].min():.2f} points between the best and worst month (spring up, winter down); "
                f"the published index swings {cal[0].max() - cal[0].min():.2f}. That is why seasonal ARIMA only helps on the unsmoothed index."})
    ns, nu = 100 * ls.mean().diff(12), 100 * lu.mean().diff(12)
    a, b = (ls.shift(-12, axis=1) - ls).to_numpy().ravel(), (lu.shift(-12, axis=1) - lu).to_numpy().ravel()
    ok = np.isfinite(a) & np.isfinite(b)
    put("sources", "smoothed", lv, "all", {
        "title": f"12-month change, average {L}: published vs unsmoothed (%)", "kind": "lines",
        "data": {"t": months(ls.columns), "series": [{"name": "published", "v": r4(ns.values)}, {"name": "unsmoothed", "v": r4(nu.values)}]},
        "y": "%", "stats": stats(100 * (a[ok] - b[ok]), "published minus unsmoothed, points"), "zero": True,
        "note": f"Over 12 months the two agree closely (correlation {np.corrcoef(a[ok], b[ok])[0, 1]:.3f}, typical gap {100 * np.sqrt(np.mean((a[ok] - b[ok]) ** 2)):.2f} points): "
                "smoothing mostly removes month-to-month noise and the seasons."})
    if (lv, "rent") in ZW:
        zr = ZW[(lv, "rent")]
        both, cols = zr.index.intersection(sm.index), zr.columns.intersection(sm.columns)
        rr = 100 * (np.log(zr.loc[both, cols]).diff(12, axis=1))
        pp = 100 * (np.log(sm.loc[both, cols]).diff(12, axis=1))
        ptr = sm.loc[both, cols] / (12 * zr.loc[both, cols])
        put("sources", "rents", lv, "all", {
            "title": f"Median {L}: 12-month change, rent vs home value (%)", "kind": "lines",
            "data": {"t": months(cols), "series": [{"name": "rent (ZORI)", "v": r4(np.nanmedian(rr, axis=0))}, {"name": "home value (ZHVI)", "v": r4(np.nanmedian(pp, axis=0))}]},
            "y": "%", "stats": stats(ptr.iloc[:, -1], "price to annual rent"), "zero": True,
            "note": f"Rents rise more steadily than values. A typical home costs {np.nanmedian(ptr.iloc[:, -1]):.1f} years of rent (middle 80%: "
                    f"{np.nanpercentile(ptr.iloc[:, -1], 10):.1f}-{np.nanpercentile(ptr.iloc[:, -1], 90):.1f}); the stats are that price-to-rent ratio."})
        put("sources", "price_to_rent", lv, "all", {
            "title": f"Median price-to-annual-rent ratio, {L}s", "kind": "lines",
            "data": {"t": months(cols), "series": [{"name": "price / (12 x rent)", "v": r4(np.nanmedian(ptr, axis=0))}]},
            "y": "years of rent", "stats": stats(ptr.iloc[:, -1], "years of rent"),
            "note": "The ratio jumped in 2021-22 when prices outran rents, and has eased since as rents kept rising and prices stalled."})

rl = RL["zip"].rename(columns={"postal_code": "zip"})
rl["zip"] = rl["zip"].str.zfill(5)
cnt = rl.groupby("zip")["m"].count()
keep = cnt[cnt >= 0.95 * rl["m"].nunique()].index
f = rl[rl["zip"].isin(keep)].dropna(subset=["active_listing_count"])
f = f.assign(cuts=f["price_reduced_share"] * f["active_listing_count"])
nat = f.groupby("m").agg(active=("active_listing_count", "sum"), cuts=("cuts", "sum"))
nat["cut"] = 100 * nat["cuts"] / nat["active"]
nat["inv"] = 100 * np.log(nat["active"]).diff(12)
sm = ZW[("zip", "all")]
nat = nat.join((100 * (np.log(sm).mean().shift(-12) - np.log(sm).mean())).rename("next12"), how="left")
lead = {c: float(nat[[c, "next12"]].dropna().corr().iloc[0, 1]) for c in ("inv", "cut")}
put("sources", "realtor_lead", "zip", "all", {
    "title": "Realtor.com listings vs Zillow's change over the next 12 months (%)", "kind": "lines",
    "data": {"t": months(nat.index), "series": [{"name": "Zillow: national change over the NEXT 12 months", "v": r4(nat["next12"].values)},
                                                {"name": "active listings vs a year earlier", "v": r4(nat["inv"].values)},
                                                {"name": "share of listings with a price cut", "v": r4(nat["cut"].values)}]},
    "y": "%", "stats": stats(nat["cut"].values, "% with a price cut"), "zero": True,
    "note": f"Listings lead prices: more homes for sale goes with lower price growth a year later (correlation {lead['inv']:.2f}), and so do more price cuts ({lead['cut']:.2f}). "
            f"Based on the {len(keep):,} zips present in 95% of months."})

DS = [("overview", "All datasets", [("coverage", "Years each dataset covers")]),
      ("zillow", "Zillow home values and rents", [("values", "Typical value (distribution)"), ("changes", "12-month change over time"), ("coverage", "Areas with a value")]),
      ("realtor", "Realtor.com listings", [(c, n) for c, n, *_ in RM]),
      ("fred", "FRED national economy", [(k, n) for k, n, *_ in FP]),
      ("permits", "Building permits", [("by_year", "Homes permitted per year"), ("per_1000", "Permits per 1,000 residents")]),
      ("population", "Population", [("growth", "Growth 2020-2025")]),
      ("acs", "American Community Survey", [("med_income", "Median household income"), ("med_rent", "Median rent"), ("med_value", "Median home value")]),
      ("households", "Households (ACS)", [("avg_hh_size", "People per household"), ("alone", "Living alone")]),
      ("schools", "School test scores (SEDA)", [("county", "County scores"), ("zip", "School district scores")]),
      ("panel", "Training table (one row per area and month)", [("rows", "Rows over time"), ("missing", "Missing data by group"), ("target_hist", "Target distribution"),
                                                             ("target_year", "Target by year"), ("corr", "Correlation with the target"), ("momentum", "Momentum: last year vs next")]),
      ("sources", "Price sources compared", [("seasonality", "Seasonality"), ("smoothed", "Smoothed vs unsmoothed"), ("realtor_lead", "Realtor.com leads prices"),
                                             ("rents", "Rents vs values"), ("price_to_rent", "Price-to-rent ratio")])]
menu = []
for key, name, views in DS:
    vs = []
    for vk, vn in views:
        have = [k.split("|") for k in V if k.startswith(f"{key}|{vk}|")]
        if have:
            vs.append({"key": vk, "name": vn, "levels": sorted({h[2] for h in have}, key=lambda x: ["zip", "county", "metro", "us", "all"].index(x)),
                       "types": [t for t in ("all", "sfr", "condo", "rent", "raw") if t in {h[3] for h in have}]})
    menu.append({"key": key, "name": name, "views": vs})
S.PRES.mkdir(parents=True, exist_ok=True)
(S.PRES / "eda.json").write_text(json.dumps({"menu": menu, "v": V}, allow_nan=False, separators=(",", ":")), encoding="utf-8")
print("views", len(V), "size MB", round((S.PRES / "eda.json").stat().st_size / 1e6, 2))
