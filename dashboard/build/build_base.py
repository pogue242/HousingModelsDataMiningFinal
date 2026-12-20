import json

import numpy as np
import pandas as pd

import sources as S
from metro_names import cbsa_to_short

OUT = S.DATA
MISS = -32768
LEVELS = ["metro", "county", "city", "zip"]
CHG = [-10, -5, -1, 1, 5, 10]
DESC = {
    "zhvi": "Zillow's typical home value (middle third of homes), smoothed and seasonally adjusted: the index the main models predict.",
    "chg12": "How much the typical home value changed over the 12 months before this date (published index).",
    "zhvi_raw": "Zillow's typical home value before smoothing and seasonal adjustment: closer to raw monthly sales, so it jumps more.",
    "chg12_raw": "12-month change of the unsmoothed index: the target of the 'unsmoothed' models.",
    "zori": "Zillow's typical asking rent for homes and apartments, smoothed.",
    "lprice": "Median asking price of homes listed for sale on Realtor.com that month.",
    "dom": "Median number of days listings stayed on the market before selling or being taken down.",
    "cut": "Share of listings whose asking price was cut that month: a sign of a cooling market.",
    "income": "Median household income from the Census American Community Survey (5-year averages, labelled by their last year).",
    "pop": "County population, Census yearly estimates.",
    "permits": "New housing units approved for building per 1,000 residents that year (Census Building Permits Survey).",
    "school": "Average test scores vs the national average, in grade levels (Stanford Education Data Archive).",
}
ORDER = ["zhvi", "chg12", "zhvi_raw", "chg12_raw", "zori", "lprice", "dom", "cut", "income", "pop", "permits", "school"]
STEMS = {"zhvi": "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month", "zhvi_raw": "zhvi_uc_sfrcondo_tier_0.33_0.67_month",
         "zori": "zori_uc_sfrcondomfr_sm_month"}
FRED_SERIES = [
    ("MORTGAGE30US", "30-year mortgage rate", "%", "level", "Average 30-year fixed mortgage rate (Freddie Mac survey), monthly average of weekly values."),
    ("DGS10", "10-year Treasury yield", "%", "level", "Interest rate on 10-year US government bonds; mortgage rates follow it."),
    ("UNRATE", "Unemployment rate", "%", "level", "Share of the labour force out of work and looking."),
    ("CPIAUCSL", "Consumer prices (inflation), change over 12 months", "%", "yoy", "Consumer Price Index, all items."),
    ("HOUST", "Housing starts", "thousand / year", "level", "New homes started, annual rate."),
    ("PERMIT", "Building permits", "thousand / year", "level", "New homes approved for building, annual rate."),
    ("WPU081", "Lumber prices, change over 12 months", "%", "yoy", "Producer price index for lumber."),
    ("WPUIP2311001", "Building materials for new homes, change over 12 months", "%", "yoy", "Producer price index of inputs to new home building."),
]


class Base:
    def __init__(self):
        z = pd.read_csv(S.zillow("zip", STEMS["zhvi"]), nrows=1)
        last = max(c for c in z.columns if c[:2] == "20")
        self.months = [f"{m:%Y-%m}" for m in pd.date_range("2000-01-31", last, freq="ME")]
        self.MI = {m: i for i, m in enumerate(self.months)}
        self.years = list(range(2000, int(last[:4]) + 1))
        self.reg = {lv: json.load(open(OUT / f"regions_{lv}.json")) for lv in LEVELS}
        self.layers = {lv: [] for lv in LEVELS}

    def write(self, lv, key, name, unit, mat, freq, enc, source, fmt, scale, breaks=None):
        mat = np.asarray(mat, float)
        rows = np.where(np.isfinite(mat).any(axis=1))[0]
        if not len(rows):
            return
        t0, t1 = int(rows[0]), int(rows[-1]) + 1
        m = mat[t0:t1]
        code = (np.log(np.where(m > 0, m, np.nan)) - enc[1]) * enc[2] if enc[0] == "log" else m * enc[1]
        np.where(np.isfinite(code), np.clip(np.round(code), -32767, 32767), MISS).astype("<i2").tofile(OUT / f"base_{lv}_{key}.bin")
        vals = m[np.isfinite(m)]
        if breaks is None:
            breaks = [float(x) for x in np.unique(np.round(np.quantile(vals, np.linspace(0, 1, 8)[1:-1]), 6))]
        self.layers[lv].append({"key": key, "name": name, "unit": unit, "freq": freq, "t0": t0, "nt": t1 - t0, "enc": list(enc),
                                "source": source, "fmt": fmt, "scale": scale, "breaks": breaks, "desc": DESC[key],
                                "matched": int(np.isfinite(m).any(axis=0).sum())})
        print(f"  {lv} {key}: {t1 - t0} x {m.shape[1]:,}")

    def zillow_wide(self, lv, kind):
        p = S.zillow(lv, STEMS[kind])
        if not p.exists():
            return None
        d = pd.read_csv(p, dtype={"RegionName": str}).set_index("RegionID").reindex(self.reg[lv]["id"])
        cols = {c[:7]: c for c in d.columns if c[:2] in ("19", "20")}
        mat = np.full((len(self.months), len(d)), np.nan)
        for t, mk in enumerate(self.months):
            if mk in cols:
                mat[t] = pd.to_numeric(d[cols[mk]], errors="coerce").to_numpy()
        return mat

    def zillow(self, lv):
        for kind, name in (("zhvi", "Home value (Zillow ZHVI)"), ("zhvi_raw", "Home value, unsmoothed index (Zillow)")):
            v = self.zillow_wide(lv, kind)
            if v is None:
                continue
            self.write(lv, kind, name, "$", v, "month", ("log", 8, 3700), "Zillow", "money", "seq")
            with np.errstate(invalid="ignore", divide="ignore"):
                ch = np.full_like(v, np.nan)
                ch[12:] = (v[12:] / v[:-12] - 1) * 100
            ck = "chg12_raw" if kind == "zhvi_raw" else "chg12"
            self.write(lv, ck, "Home value, change over the last 12 months" + (" (unsmoothed index)" if kind == "zhvi_raw" else ""),
                       "%", ch, "month", ("lin", 100), "Zillow", "pct", "div", CHG)
        r = self.zillow_wide(lv, "zori")
        if r is not None:
            self.write(lv, "zori", "Rent (Zillow ZORI)", "$ / month", r, "month", ("lin", 2), "Zillow", "money", "seq")

    def realtor(self, lv):
        f = {"zip": "Zip", "county": "County", "metro": "Metro"}[lv]
        keycol = {"zip": "postal_code", "county": "county_fips", "metro": "cbsa_code"}[lv]
        d = pd.read_csv(S.raw("realtor") / f"RDC_Inventory_Core_Metrics_{f}_History.csv", dtype={keycol: str}, low_memory=False,
                        usecols=["month_date_yyyymm", keycol, "median_days_on_market", "price_reduced_share", "median_listing_price"]
                        + (["cbsa_title"] if lv == "metro" else []))
        R = self.reg[lv]
        if lv == "zip":
            km = {str(z).zfill(5): i for i, z in enumerate(R["name"])}
        elif lv == "county":
            km = {f_: i for i, f_ in enumerate(R["fips"])}
        else:
            t = d[[keycol, "cbsa_title"]].dropna().drop_duplicates()
            short = cbsa_to_short(list(t["cbsa_title"]), [n for n in R["name"] if n])
            pos = {n: i for i, n in enumerate(R["name"])}
            km = {c: pos[short[tt]] for c, tt in zip(t[keycol], t["cbsa_title"]) if short.get(tt) in pos}
        key = d[keycol].astype(str).str.zfill(5) if lv in ("zip", "county") else d[keycol]
        ym = pd.to_numeric(d["month_date_yyyymm"], errors="coerce")
        tt = ym.dropna().astype(int).astype(str)
        d["t"] = (tt.str[:4] + "-" + tt.str[4:6]).map(self.MI)
        d["i"] = key.map(km)
        d = d[d["i"].notna() & d["t"].notna()]
        out = {}
        for c in ["median_days_on_market", "price_reduced_share", "median_listing_price"]:
            mat = np.full((len(self.months), len(R["id"])), np.nan)
            mat[d["t"].to_numpy(int), d["i"].to_numpy(int)] = pd.to_numeric(d[c], errors="coerce").to_numpy()
            out[c] = mat
        self.write(lv, "lprice", "Median listing price (Realtor.com)", "$", out["median_listing_price"], "month", ("log", 8, 3700), "Realtor.com", "money", "seq")
        self.write(lv, "dom", "Median days on market (Realtor.com)", "days", out["median_days_on_market"], "month", ("lin", 10), "Realtor.com", "num", "seq")
        self.write(lv, "cut", "Share of listings with a price cut (Realtor.com)", "%", out["price_reduced_share"] * 100, "month", ("lin", 100), "Realtor.com", "pct0", "seq")

    def acs_income(self, lv):
        kind = "zcta" if lv == "zip" else "county"
        R = self.reg[lv]
        lk = {str(z).zfill(5): i for i, z in enumerate(R["name"])} if lv == "zip" else {f_: i for i, f_ in enumerate(R["fips"])}
        mat = np.full((len(self.years), len(R["id"])), np.nan)
        for f in sorted(S.raw("acs").glob(f"acs5_{kind}_*.csv")):
            y = int(f.stem.rsplit("_", 1)[1])
            if y not in self.years:
                continue
            d = pd.read_csv(f, dtype=str)
            key = d["zip code tabulation area"] if kind == "zcta" else d["state"].str.zfill(2) + d["county"].str.zfill(3)
            i = key.map(lk)
            v = pd.to_numeric(d["med_income"], errors="coerce")
            ok = i.notna() & (v > 0)
            mat[self.years.index(y), i[ok].astype(int)] = v[ok]
        self.write(lv, "income", "Median household income (ACS 5-year)", "$", mat, "year", ("log", 8, 3700), "Census ACS", "money", "seq")

    def county_annual(self):
        R = self.reg["county"]
        fi = {f_: i for i, f_ in enumerate(R["fips"])}
        Y = {y: t for t, y in enumerate(self.years)}
        P = np.full((len(self.years), len(R["id"])), np.nan)
        for f in ["co-est00int-tot.csv", "co-est2020-alldata.csv", "co-est2025-alldata.csv"]:
            p = S.raw("census_pop") / f
            if not p.exists():
                continue
            d = pd.read_csv(p, encoding="latin-1", dtype={"STATE": str, "COUNTY": str})
            d = d[d["SUMLEV"] == 50]
            idx = (d["STATE"].str.zfill(2) + d["COUNTY"].str.zfill(3)).map(fi)
            for c in d.columns:
                if c.startswith("POPESTIMATE") and c[11:].isdigit() and int(c[11:]) in Y:
                    ok = idx.notna()
                    P[Y[int(c[11:])], idx[ok].astype(int)] = pd.to_numeric(d.loc[ok, c], errors="coerce")
        self.write("county", "pop", "Population (Census estimates)", "people", P, "year", ("log", 0, 2000), "Census", "int", "seq")
        bp = []
        for f in sorted(S.raw("bps").glob("co*a.txt")):
            d = pd.read_csv(f, skiprows=3, header=None, dtype=str)[[0, 1, 2, 7, 10, 13, 16]]
            d.columns = ["year", "s", "c", "u1", "u2", "u34", "u5"]
            bp.append(d)
        bp = pd.concat(bp)
        bp["i"] = (bp["s"].str.zfill(2) + bp["c"].str.zfill(3)).map(fi)
        bp["units"] = bp[["u1", "u2", "u34", "u5"]].apply(pd.to_numeric, errors="coerce").sum(axis=1)
        bp["t"] = pd.to_numeric(bp["year"], errors="coerce").map(Y)
        bp = bp[bp["i"].notna() & bp["t"].notna()]
        U = np.full_like(P, np.nan)
        U[bp["t"].astype(int), bp["i"].astype(int)] = bp["units"]
        with np.errstate(invalid="ignore", divide="ignore"):
            self.write("county", "permits", "New homes permitted per 1,000 people (Census BPS)", "per 1,000", U / P * 1000,
                       "year", ("lin", 100), "Census BPS", "num1", "seq")
        sc = pd.read_csv(S.raw("seda") / "seda_county_annual_cs_6.0.csv", usecols=["sedacounty", "year", "subgroup", "cs_mn_avg_ol"])
        sc = sc[sc["subgroup"] == "all"].groupby(["sedacounty", "year"])["cs_mn_avg_ol"].mean().reset_index()
        sc["i"] = sc["sedacounty"].astype(int).astype(str).str.zfill(5).map(fi)
        sc["t"] = sc["year"].map(Y)
        sc = sc[sc["i"].notna() & sc["t"].notna()]
        Sm = np.full_like(P, np.nan)
        Sm[sc["t"].astype(int), sc["i"].astype(int)] = sc["cs_mn_avg_ol"]
        self.write("county", "school", "Test scores vs the national average (SEDA, grade levels)", "grade levels", Sm, "year",
                   ("lin", 1000), "SEDA", "num2", "div", [-1, -0.5, -0.15, 0.15, 0.5, 1])


def national():
    out = []
    for key, name, unit, how, desc in FRED_SERIES:
        p = S.raw("fred") / f"{key}.csv"
        if not p.exists():
            continue
        d = pd.read_csv(p)
        d.columns = ["date", "v"]
        d["date"] = pd.to_datetime(d["date"])
        d["v"] = pd.to_numeric(d["v"], errors="coerce")
        s = d.dropna().set_index("date")["v"].resample("MS").mean().dropna()
        if how == "yoy":
            s = (s / s.shift(12) - 1) * 100
        s = s[s.index >= "2000-01-01"].dropna()
        out.append({"key": key, "name": name, "unit": unit, "desc": desc, "dates": [t.strftime("%Y-%m") for t in s.index],
                    "values": [round(float(x), 3) for x in s.to_numpy()]})
    print(f"  national: {len(out)} FRED series")
    return out


def main():
    B = Base()
    for lv in LEVELS:
        B.zillow(lv)
    for lv in ("zip", "county", "metro"):
        B.realtor(lv)
    for lv in ("zip", "county"):
        B.acs_income(lv)
    B.county_annual()
    levels = {lv: sorted(vs, key=lambda v: ORDER.index(v["key"])) for lv, vs in B.layers.items()}
    json.dump({"months": B.months, "years": B.years, "levels": levels, "national": national()},
              open(OUT / "base.json", "w"), separators=(",", ":"))
    print("base.json:", {lv: [v["key"] for v in vs] for lv, vs in levels.items()})


if __name__ == "__main__":
    main()
