import numpy as np
import pandas as pd

from paths import DATA, raw

RAW = raw("seda")
OUT = DATA


def county():
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(RAW / "seda_county_annual_cs_6.0.csv",
                     usecols=["sedacounty", "year", "subgroup", "cs_mn_avg_eb"])
    df = df[df["subgroup"] == "all"]
    df["fips"] = df["sedacounty"].astype(int).astype(str).str.zfill(5)
    df = df.sort_values(["fips", "year"])
    df["sch_cty_score"] = df["cs_mn_avg_eb"]
    df["sch_cty_score_chg3"] = df.groupby("fips")["cs_mn_avg_eb"].diff(3)
    last = df[df["year"] == 2019]
    ext = pd.concat([last.assign(year=y) for y in range(2020, 2027)])
    df = pd.concat([df, ext])
    out = df[["fips", "year", "sch_cty_score", "sch_cty_score_chg3"]].rename(columns={"year": "sch_year"})
    out.to_parquet(OUT / "schools_county.parquet", index=False)
    print("county", out.shape)


def zipcodes():
    dist = pd.read_csv(RAW / "seda_geodist_pool_cs_6.0.csv",
                       usecols=["sedalea", "subgroup", "cs_mn_avg_eb", "cs_mn_lrn_eb", "cs_mn_tav_eb"])
    dist = dist[dist["subgroup"] == "all"]
    dist["LEAID"] = dist["sedalea"].astype(int).astype(str).str.zfill(7)
    xw = pd.read_excel(RAW / "grf/GRF25/grf25_lea_zcta5ce20.xlsx", dtype={"LEAID": str, "ZCTA5CE20": str})
    xw["LEAID"] = xw["LEAID"].str.zfill(7)
    xw = xw[xw["ZCTA5CE20"].str.strip("0") != ""]
    m = xw.merge(dist, on="LEAID", how="inner")
    m["w"] = m["LANDAREA"].clip(lower=1e-6)
    g = m.groupby("ZCTA5CE20")
    out = pd.DataFrame({
        "sch_dist_avg": g.apply(lambda d: np.average(d["cs_mn_avg_eb"], weights=d["w"])),
        "sch_dist_lrn": g.apply(lambda d: np.average(d["cs_mn_lrn_eb"].fillna(d["cs_mn_lrn_eb"].mean()), weights=d["w"])),
        "sch_dist_trend": g.apply(lambda d: np.average(d["cs_mn_tav_eb"].fillna(d["cs_mn_tav_eb"].mean()), weights=d["w"])),
    }).reset_index().rename(columns={"ZCTA5CE20": "zip"})
    out.to_parquet(OUT / "schools_zip.parquet", index=False)
    print("zip", out.shape, out.describe().round(3).to_dict())


if __name__ == "__main__":
    county()
    zipcodes()
