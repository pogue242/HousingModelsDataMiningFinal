import argparse, gzip, json, os, struct, sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TYPES = ["houses", "condos", "coops"]
BORO = {1: "Manhattan", 2: "Bronx", 3: "Brooklyn", 4: "Queens", 5: "Staten Island"}
LU = ["1-2 family", "Multifamily walk-up", "Multifamily elevator", "Mixed residential/commercial",
      "Commercial/office", "Industrial/manufacturing", "Transportation/utility", "Public facilities/institutions",
      "Open space/recreation", "Parking", "Vacant land", "Other/unknown"]


def read_pack(path):
    u = gzip.decompress(open(path, "rb").read())
    hl = struct.unpack("<I", u[4:8])[0]
    head = json.loads(u[8:8 + hl])
    base = -(-(8 + hl) // 8) * 8
    return {k: np.frombuffer(u, dtype="<" + t, count=n, offset=base + off) for k, (t, off, n) in head["sections"].items()}


def write_tiles(path, gdf, layer, minzoom, maxzoom, simplification):
    if path.exists():
        path.unlink()
    pyogrio.write_dataframe(gdf, path, driver="PMTiles", layer=layer, dataset_options={
        "NAME": layer, "MINZOOM": str(minzoom), "MAXZOOM": str(maxzoom), "MAX_SIZE": "20000000",
        "MAX_FEATURES": "5000000", "SIMPLIFICATION": str(simplification)})
    print(f"{path.name}: {len(gdf):,} shapes, {path.stat().st_size / 1e6:.1f} MB", flush=True)


def mdape(err):
    return round(float(np.median(np.abs(err))), 2) if len(err) else None


SOURCES = [
    ("nyc_sales", "historical_nyc_sample.csv", "NYC DOF rolling sales", "Every recorded NYC property sale, 2003-2026. The rows the models learn from and the target (sale price).",
     "2.17M rows, 21 columns", ["BOROUGH", "NEIGHBORHOOD", "BUILDING CLASS CATEGORY", "ADDRESS", "SALE PRICE", "SALE DATE"]),
    ("pluto", "pluto_sample.csv", "PLUTO", "Every NYC tax lot (26v3 snapshot): building area, floors, units, zoning, year built, coordinates.",
     "850k rows, 108 columns", ["borough", "address", "landuse", "numfloors", "unitstotal", "yearbuilt", "bldgarea"]),
    ("dof_assessments", "roll_fy2009_2027_combined_sample.csv", "DOF assessment rolls", "Tax assessment rolls FY2009-FY2027. Fills condo unit sizes and gives the city's market value.",
     "21.2M rows, 139 columns", None),
    ("realtor", "nyc_listings_sample.csv", "Realtor.com listings", "Listings and sales: bedrooms, bathrooms, square feet, HOA fee.",
     "370k rows, 39 columns", ["street", "zip_code", "beds", "full_baths", "sqft", "sold_price"]),
    ("deeds", "deeds_master_sample.csv", "ACRIS deeds", "Deed records 2002-2026. Used only for cleaning: flags non-market sales (family transfers, bank and government sales).",
     "about 6M deeds", None),
    ("zillow", "home_value_index_sample.csv", "Zillow home value index", "Typical home value by zip code, monthly. The value two months before a sale is a model input.",
     "63k rows, 330 columns", ["home_type", "RegionName", "City", "2025-01-31", "2026-01-31"]),
]


def datasets(sdir):
    out = []
    for key, f, name, what, full, cols in SOURCES:
        d = pd.read_csv(sdir / key / f, dtype=str, low_memory=False)
        use = [c for c in (cols or []) if c in d.columns] or list(d.columns[:6])
        filled = d.notna().mean()
        out.append({"key": key, "name": name, "what": what, "full": full, "sampleCols": int(d.shape[1]),
                    "emptyCols": int((filled == 0).sum()), "mostlyEmpty": int((filled < .1).sum()),
                    "cols": use, "rows": d[use].head(5).fillna("").values.tolist()})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lp", default=str(Path.home() / "Documents/LotProfiler/Versions/1.9.2"))
    pred = next((p for p in [ROOT / "ModelA/best_models/predictions/predictions.csv",
                             ROOT / "data/raw/model_a/predictions.csv"] if p.exists()),
                ROOT / "ModelA/best_models/predictions/predictions.csv")
    ap.add_argument("--pred", default=str(pred))
    ap.add_argument("--skip-lots", action="store_true", help="do not rebuild the every-lot tiles")
    a = ap.parse_args()
    lp, out = Path(a.lp), HERE / "data_a"
    out.mkdir(exist_ok=True)

    P = read_pack(lp / "data/26v2/core.lpk")
    lot_bbl = P["blkKey"][P["blk"]].astype(np.int64) * 10000 + P["lotno"]
    lots = gpd.read_parquet(lp / "work/26v2_lots.parquet")
    lots["bbl"] = lot_bbl[lots["i"].to_numpy()]

    s = pd.read_csv(a.pred, dtype={"apartment": str})
    s["lot"] = s["bbl"].where(s["bbl"].isin(set(lot_bbl.tolist())))
    miss = s["lot"].isna()
    pts = gpd.GeoDataFrame(s.loc[miss, ["latitude", "longitude"]],
                           geometry=gpd.points_from_xy(s.loc[miss, "longitude"], s.loc[miss, "latitude"]), crs=4326)
    hit = gpd.sjoin(pts, lots[["bbl", "geometry"]], how="left", predicate="within")
    hit = hit[~hit.index.duplicated()]
    s.loc[miss, "lot"] = hit["bbl"]
    print(f"sales {len(s):,}; on a PLUTO lot by BBL {int((~miss).sum()):,}, by location {int(hit['bbl'].notna().sum()):,}, "
          f"not placed {int(s['lot'].isna().sum()):,}", flush=True)

    s = s[s["lot"].notna()].copy()
    s["lot"] = s["lot"].astype(np.int64)
    s["t"] = s["type"].map({t: k for k, t in enumerate(TYPES)})
    g = s.groupby("lot")
    agg = pd.DataFrame({
        "n": g.size(),
        "t": g["t"].agg(lambda v: int(v.mode().iloc[0])),
        "e": g["error_pct"].median().round(0),
        "ae": g["error_pct"].apply(lambda v: np.median(np.abs(v))).round(0),
        "a": (g["actual_price"].median() / 1000).round(0),
        "p": (g["predicted_price_best_1yr"].median() / 1000).round(0),
        "v": (g["value_now"].median() / 1000).round(0),
        "g5": ((g["value_5y"].median() / g["value_now"].median() - 1) * 100).round(0),
    }).reset_index()
    sold = lots[["bbl", "geometry"]].merge(agg, left_on="bbl", right_on="lot").drop(columns="lot")
    sold["bbl"] = sold["bbl"].astype(str)
    for c in ["n", "t", "e", "ae", "a", "p", "v", "g5"]:
        sold[c] = sold[c].astype(np.int32)
    write_tiles(out / "sold.pmtiles", sold, "sold", 10, 16, 0.5)

    if not a.skip_lots:
        allg = lots[["lu", "yb", "fl", "ub", "geometry"]].copy()
        allg["bbl"] = lots["bbl"].astype(str)
        write_tiles(out / "lots.pmtiles", allg, "lots", 13, 15, 1.0)

    cols = ["type", "address", "apartment", "sale_date", "actual_price", "predicted_price_best_1yr", "error_pct",
            "sqft", "year_built", "beds", "value_now", "value_1y", "value_2y", "value_3y", "value_4y", "value_5y"]
    clean = lambda x: None if (isinstance(x, float) and np.isnan(x)) else (int(x) if isinstance(x, np.integer) or (isinstance(x, float) and x.is_integer()) else x)
    rec = {}
    for lot, d in s.sort_values("sale_date").groupby("lot"):
        rec[str(lot)] = {"c": [round(float(d["longitude"].median()), 5), round(float(d["latitude"].median()), 5)],
                         "s": [[clean(x) for x in row] for row in d[cols].itertuples(index=False)]}
    json.dump({"cols": cols, "lots": rec}, open(out / "sales.json", "w", encoding="utf-8"), separators=(",", ":"))

    s["boro"] = s["borough"]
    summ = {
        "n": int(len(s)), "lots": int(len(agg)),
        "byType": {t: {"n": int((s.type == t).sum()), "mdape": mdape(s.loc[s.type == t, "error_pct"]),
                       "within10": round(float((s.loc[s.type == t, "error_pct"].abs() <= 10).mean() * 100), 1),
                       "within20": round(float((s.loc[s.type == t, "error_pct"].abs() <= 20).mean() * 100), 1)} for t in TYPES},
        "byBoro": {b: {t: mdape(s.loc[(s.boro == b) & (s.type == t), "error_pct"]) for t in TYPES} for b in BORO.values()},
        "all": {"mdape": mdape(s["error_pct"]), "within20": round(float((s["error_pct"].abs() <= 20).mean() * 100), 1)},
        "landUse": LU,
    }
    json.dump(summ, open(out / "summary.json", "w", encoding="utf-8"), indent=1)
    json.dump(datasets(Path(a.pred).parent / "samples"), open(out / "datasets.json", "w", encoding="utf-8"), separators=(",", ":"))
    for f in sorted(out.iterdir()):
        print(f"  {f.name}: {f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    sys.exit(main())
