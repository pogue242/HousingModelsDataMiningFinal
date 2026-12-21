import json
import os
import shutil
import urllib.request
import zipfile

import numpy as np
import pandas as pd

import sources as S
from metro_names import cbsa_to_short

OUT = str(S.DATA)
GEO = str(S.GEO) + "/"
NA16, NA8 = -32768, -128
STEM = "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month"

PRED = {
    "metro": ("metro_all_12m_train_all_fixed", "metro_all_train_all_fixed", "Metro model, trained on every month", "2014–2025, every month"),
    "county": ("county_all_12m_train_all_fixed", "county_all_train_all_fixed", "County model, trained on every month", "2014–2025, every month"),
    "city": ("city_all_all_12m_train_all_long", "city_all_all_train_all_long", "City model, trained on every month", "2014–2025, every month"),
    "zip": ("zip_all_all_12m_train_all_long", "zip_all_all_train_all_long", "Main model: every zip, with census & school data", "2014–2025, every month"),
}
MODELS = ["main", "ar", "lgbm", "lgbm_rel"]
COLS = {"main": "p_ar+ens_xs", "ar": "p_ar", "lgbm": "p_lgbm", "lgbm_rel": "p_ar+lgbm_rel"}


def fetch_geo():
    if not os.path.exists(GEO + "us_atlas/counties-10m.json"):
        os.makedirs(GEO + "us_atlas", exist_ok=True)
        urllib.request.urlretrieve("https://cdn.jsdelivr.net/npm/us-atlas@3.0.1/counties-10m.json", GEO + "us_atlas/counties-10m.json")
    if not os.path.exists(GEO + "gazetteer/2023_Gaz_zcta_national.txt"):
        os.makedirs(GEO + "gazetteer", exist_ok=True)
        z = GEO + "gazetteer/2023_Gaz_zcta_national.zip"
        urllib.request.urlretrieve("https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2023_Gazetteer/2023_Gaz_zcta_national.zip", z)
        zipfile.ZipFile(z).extractall(GEO + "gazetteer")
        os.remove(z)


def load_zhvi(level):
    return pd.read_csv(S.zillow(level, STEM), dtype={"RegionName": str, "StateCodeFIPS": str, "MunicipalCodeFIPS": str})


def nan_none(o):
    if isinstance(o, float):
        return None if o != o or o in (float("inf"), float("-inf")) else o
    if isinstance(o, dict):
        return {k: nan_none(v) for k, v in o.items()}
    if isinstance(o, list):
        return [nan_none(v) for v in o]
    return o


def rnd(x, k=4):
    return None if pd.isna(x) else round(float(x), k)


class Builder:
    def __init__(self):
        fetch_geo()
        os.makedirs(OUT, exist_ok=True)
        self.zip_raw = load_zhvi("zip")
        self.months = [c for c in self.zip_raw.columns if c[:2] in ("19", "20") and c[4] == "-"]
        self.mi = {m: i for i, m in enumerate(self.months)}
        self.qidx = [i for i, m in enumerate(self.months) if int(m[5:7]) % 3 == 0]
        print("months", self.months[0], self.months[-1], len(self.months), "quarter frames", len(self.qidx))

    def value_matrix(self, raw):
        v = raw.reindex(columns=self.months).to_numpy(dtype="float64")
        with np.errstate(divide="ignore", invalid="ignore"):
            lv = np.log(v)
        return np.where(np.isfinite(lv), np.round(lv * 2000), NA16).astype("int16")

    def regions(self):
        gaz = pd.read_csv(GEO + "gazetteer/2023_Gaz_zcta_national.txt", sep="\t", dtype={"GEOID": str})
        gaz.columns = [c.strip() for c in gaz.columns]
        gaz = gaz.set_index("GEOID")[["INTPTLAT", "INTPTLONG"]]
        metro_raw = load_zhvi("metro")
        self.us_row = metro_raw[metro_raw["RegionType"] == "country"]
        metro_raw = metro_raw[metro_raw["RegionType"] != "country"].copy()
        zr = self.zip_raw.copy()
        short_of_full = cbsa_to_short(sorted(zr["Metro"].dropna().unique()), list(metro_raw["RegionName"]))
        zr["lat"] = zr["RegionName"].map(gaz["INTPTLAT"])
        zr["lon"] = zr["RegionName"].map(gaz["INTPTLONG"])
        print("zips with centroid", zr["lat"].notna().mean().round(4), len(zr))
        zr = zr[zr["lat"].notna()].copy()
        zr["metro_short"] = zr["Metro"].map(short_of_full)

        city = load_zhvi("city")
        city = city.join(zr.groupby(["City", "State"])[["lat", "lon"]].median(), on=["RegionName", "State"])
        print("cities with location", city["lat"].notna().mean().round(4), len(city))
        city = city[city["lat"].notna()].copy()
        city["metro_short"] = city["Metro"].map(short_of_full)

        county = load_zhvi("county")
        county["fips"] = county["StateCodeFIPS"].str.zfill(2) + county["MunicipalCodeFIPS"].str.zfill(3)
        county["metro_short"] = county["Metro"].map(short_of_full)
        county = county.join(zr.groupby(["CountyName", "State"])[["lat", "lon"]].median(), on=["RegionName", "State"])

        full_of_short = {v: k for k, v in short_of_full.items()}
        metro_raw["full"] = metro_raw["RegionName"].map(full_of_short)
        metro_raw = metro_raw.join(zr.groupby("Metro")[["lat", "lon"]].median(), on="full")
        metro_raw["State"] = metro_raw["RegionName"].str.split(", ").str[-1].str[:2]
        print("metros with location", metro_raw["lat"].notna().mean().round(4), len(metro_raw))
        return metro_raw, county, city, zr

    def load_preds(self, level):
        f, live, name, tests = PRED[level]
        cols = ["date", "RegionID", "y_all_12m", "p_ar", "p_lgbm", "p_ar+lgbm_rel", "p_ar+ridge_xs", "p_ar+ens_xs", "p_momentum"]
        d = pd.read_parquet(S.MONTHLY / f"preds_{f}.parquet", columns=cols)
        d = d[d["date"] >= S.TEST_START]
        pf = S.LIVE / f"pending_{live}.parquet"
        pending = []
        if pf.exists():
            p = pd.read_parquet(pf)
            p = p[p["date"] > d["date"].max()].copy()
            p["y_all_12m"] = np.nan
            d = pd.concat([d, p[d.columns]], ignore_index=True)
            pending = sorted(p["date"].dt.strftime("%Y-%m-%d").map(self.mi).dropna().astype(int).unique().tolist())
            print(level, "pending forecasts", len(p), "rows on", len(pending), "dates")
        d["m"] = d["date"].dt.strftime("%Y-%m-%d").map(self.mi)
        d = d[d["m"].notna()].copy()
        d["m"] = d["m"].astype(int)
        g = d.groupby("m")
        nat = g["p_ar"].transform("mean")
        err = float(np.abs(nat + ((d["p_ar+lgbm_rel"] - nat) + (d["p_lgbm"] - g["p_lgbm"].transform("mean"))
                                  + (d["p_ar+ridge_xs"] - nat)) / 3 - d["p_ar+ens_xs"]).max())
        print(level, "forecast rows", len(d), "areas", d["RegionID"].nunique(), "formula check max err", err)
        return d, err, pending

    def build(self, level, reg, chunk_col):
        preds, ferr, pending = self.load_preds(level)
        N = len(reg)
        V = self.value_matrix(reg)
        pmonths = sorted(preds["m"].unique())
        pmi = {m: i for i, m in enumerate(pmonths)}
        PM = len(pmonths)
        pos = pd.Series(np.arange(N), index=reg["RegionID"].to_numpy())
        preds = preds[preds["RegionID"].isin(pos.index)]
        r = pos.loc[preds["RegionID"]].to_numpy()
        c = preds["m"].map(pmi).to_numpy()
        P = np.full((len(MODELS), PM, N), np.nan)
        for k, m in enumerate(MODELS):
            P[k, c, r] = preds[COLS[m]].to_numpy()
        print(level, "areas with forecasts", int(np.isfinite(P[0]).any(axis=0).sum()), "of", N)
        qpm = [m for m in pmonths if m in set(self.qidx)]
        q16 = V[:, self.qidx].T.copy()
        P8 = P[:, [pmi[m] for m in qpm], :]
        i8 = np.where(np.isfinite(P8), np.clip(np.round(P8 * 250), -127, 127), NA8).astype("int8")
        with open(f"{OUT}/map_{level}.bin", "wb") as f:
            f.write(q16.astype("<i2").tobytes())
            f.write(i8.tobytes())
        P16 = np.where(np.isfinite(P), np.clip(np.round(P * 10000), -32767, 32767), NA16).astype("<i2")
        chunks, start = [], 0
        for key, g in reg.groupby(chunk_col, sort=False):
            n = len(g)
            sl = slice(start, start + n)
            with open(f"{OUT}/detail_{level}_{key}.bin", "wb") as f:
                f.write(V[sl].astype("<i2").tobytes())
                f.write(np.ascontiguousarray(P16[:, :, sl]).tobytes())
            chunks.append({"key": key, "start": start, "n": n})
            start += n
        Y = np.full((PM, N), np.nan)
        Y[c, r] = preds["y_all_12m"].to_numpy()
        mom = np.full((PM, N), np.nan)
        mom[c, r] = preds["p_momentum"].to_numpy()
        rm = lambda p: np.sqrt(np.nanmean((p - Y) ** 2, axis=1))
        ok = np.isfinite(Y) & np.isfinite(P[0])
        pooled = lambda p: float(np.sqrt(np.nanmean(np.where(ok, (p - Y) ** 2, np.nan))))
        with np.errstate(invalid="ignore"):
            info = {
                "model": PRED[level][2], "tests": PRED[level][3], "formula_max_err": ferr,
                "predMonths": [int(m) for m in pmonths], "mapPredMonths": [int(m) for m in qpm],
                "nat": np.round(np.nanmean(P[1], axis=1), 5).tolist(), "lgbmMean": np.round(np.nanmean(P[2], axis=1), 5).tolist(),
                "actualMean": np.round(np.nanmean(Y, axis=1), 5).tolist(),
                "rmseByMonth": {"main": np.round(rm(P[0]), 5).tolist(), "ar": np.round(rm(P[1]), 5).tolist(),
                                "lgbm": np.round(rm(P[2]), 5).tolist(), "momentum": np.round(rm(mom), 5).tolist()},
                "rmse": {"main": pooled(P[0]), "ar": pooled(P[1]), "lgbm": pooled(P[2]), "momentum": pooled(mom)},
                "nPred": int(ok.sum()), "chunks": chunks, "N": N,
                "pendingMonths": pending, "pendingModel": "the same model", "mapK": len(MODELS),
                "coverage": (V != NA16).sum(axis=0).astype(int).tolist(),
                "predCount": np.isfinite(P[0]).sum(axis=1).astype(int).tolist(),
            }
        print(f"{level}: {len(chunks)} detail files")
        return info

    def write_regions(self, level, reg, fields):
        recs = {k: [rnd(v) if k in ("lat", "lon") else (None if pd.isna(v) else v) for v in reg[col]] for k, col in fields.items()}
        json.dump(recs, open(f"{OUT}/regions_{level}.json", "w"), separators=(",", ":"))


def main():
    B = Builder()
    metro, county, city, zips = B.regions()
    meta = {"months": B.months, "quarterFrames": B.qidx, "levels": {}}
    mr = metro.sort_values("SizeRank").reset_index(drop=True)
    mr["chunk"] = "all"
    meta["levels"]["metro"] = B.build("metro", mr, "chunk")
    B.write_regions("metro", mr, {"id": "RegionID", "name": "RegionName", "state": "State", "rank": "SizeRank",
                                  "full": "full", "lat": "lat", "lon": "lon"})
    cr = county.sort_values("SizeRank").reset_index(drop=True)
    cr["chunk"] = "all"
    meta["levels"]["county"] = B.build("county", cr, "chunk")
    B.write_regions("county", cr, {"id": "RegionID", "name": "RegionName", "state": "State", "rank": "SizeRank",
                                   "fips": "fips", "metro": "metro_short", "lat": "lat", "lon": "lon"})
    ct = city.sort_values(["State", "SizeRank"]).reset_index(drop=True)
    meta["levels"]["city"] = B.build("city", ct, "State")
    B.write_regions("city", ct, {"id": "RegionID", "name": "RegionName", "state": "State", "rank": "SizeRank",
                                 "county": "CountyName", "metro": "metro_short", "lat": "lat", "lon": "lon"})
    zz = zips.sort_values(["State", "SizeRank"]).reset_index(drop=True)
    meta["levels"]["zip"] = B.build("zip", zz, "State")
    B.write_regions("zip", zz, {"id": "RegionID", "name": "RegionName", "state": "State", "rank": "SizeRank",
                                "city": "City", "county": "CountyName", "metro": "metro_short", "lat": "lat", "lon": "lon"})
    meta["us"] = [None if v == NA16 else int(v) for v in B.value_matrix(B.us_row)[0]]
    meta["counts"] = {lv: meta["levels"][lv]["N"] for lv in meta["levels"]}
    json.dump(nan_none(meta), open(f"{OUT}/meta.json", "w"), separators=(",", ":"))
    shutil.copy(GEO + "us_atlas/counties-10m.json", f"{OUT}/counties-10m.json")
    for lv, i in meta["levels"].items():
        print(lv, {k: round(v, 4) for k, v in i["rmse"].items()}, "n", i["nPred"])


if __name__ == "__main__":
    main()
