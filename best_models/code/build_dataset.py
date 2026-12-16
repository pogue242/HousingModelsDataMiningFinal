"""Build the joined sales table (writes into best_models/data/).

DOF sales (base) + ACRIS flags (for cleaning only) + ZHVI (lag 2) + PLUTO + Realtor (address crosswalk)
+ DOF assessment rolls (unit size and share; market value by fiscal year, attached date-safely in lib.add_features).
Writes table.parquet, zhvi.parquet and roll_mv.parquet into best_models/data/. The first run also caches roll.parquet
(a compact extract of the 21 GB combined roll CSV, about 5 minutes to read); later runs reuse it.
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

D = str(Path(__file__).resolve().parents[2] / "datasets") + "/"  # repo/datasets: put the full CSVs here
OUT = str(Path(__file__).resolve().parents[1] / "data") + "/"
Path(OUT).mkdir(exist_ok=True)
RES = ["01", "02", "03", "04", "09", "10", "12", "13", "15", "17"]

# ---------- address normalisation (shared by DOF, PLUTO, Realtor) ----------
WORDS = {"AVENUE": "AVE", "AV": "AVE", "STREET": "ST", "ROAD": "RD", "PLACE": "PL", "BOULEVARD": "BLVD",
         "DRIVE": "DR", "LANE": "LN", "COURT": "CT", "TERRACE": "TER", "PARKWAY": "PKWY", "EAST": "E",
         "WEST": "W", "NORTH": "N", "SOUTH": "S", "SQUARE": "SQ", "HIGHWAY": "HWY", "EXPRESSWAY": "EXPY",
         "TURNPIKE": "TPKE", "CIRCLE": "CIR", "PLAZA": "PLZ", "BEACH": "BCH", "SAINT": "ST", "FORT": "FT"}


def norm_street(s):
    s = s.fillna("").str.upper().str.replace(r"[^\w\s-]", " ", regex=True)
    s = s.str.replace(r"\b(\d+)(ST|ND|RD|TH)\b", r"\1", regex=True)
    s = s.str.split().map(lambda ws: " ".join(WORDS.get(w, w) for w in ws))
    return s


def norm_unit(s):
    s = s.fillna("").astype(str).str.upper()
    s = s.str.replace(r"\b(APT|APARTMENT|UNIT|STE|SUITE|NO|FL|FLOOR)\b|#|\.|\s", "", regex=True)
    return s.str.lstrip("0")


# ---------- DOF sales ----------
s = pd.read_csv(D + "nyc_sales/historical_nyc.csv", low_memory=False)
s.columns = s.columns.str.lower().str.replace(" ", "_")
s["code"] = s.building_class_category.str[:2]
s = s[s.code.isin(RES) & (s.sale_price > 10_000)].copy()
s["date"] = pd.to_datetime(s.sale_date)
s = s[~s.duplicated(["borough", "block", "date", "sale_price"], keep=False)]
for c in ["gross_square_feet", "land_square_feet", "year_built", "residential_units", "total_units", "zip_code"]:
    s[c] = s[c].replace(0, np.nan)
s["kind"] = np.where(s.code.isin(["01", "02", "03"]), "sfr", np.where(s.code.isin(["09", "10", "17"]), "coop", "condo"))
s["y"] = np.log(s.sale_price)
s["t"] = (s.date.dt.year - 2003) * 12 + s.date.dt.month
s["m"] = s.date.dt.to_period("M")
s["bbl"] = s.borough * 1_000_000_000 + s.block * 10_000 + s.lot
s["zip"] = s.zip_code.fillna(0).astype(int).astype(str)
addr = s.address.fillna("").str.split(",", n=1, expand=True)
s["house"] = addr[0].str.strip().str.extract(r"^([\d-]+[A-Z]?)\s")[0]
s["street_n"] = norm_street(addr[0].str.strip().str.replace(r"^[\d-]+[A-Z]?\s+", "", regex=True))
s["unit_n"] = norm_unit(s.apartment_number.where(s.apartment_number.notna(), addr[1]))
s["unit_key"] = s.bbl.astype(str) + "|" + s.unit_n
print("DOF rows:", len(s))

# ---------- ACRIS flags (cleaning only, never features) ----------
ID = {"document_id": str}
master = pd.read_csv(D + "deeds/deeds_master.csv", dtype=ID,
                     usecols=["document_id", "doc_type", "document_date", "document_amt", "percent_trans"]).drop_duplicates("document_id")
master["document_date"] = pd.to_datetime(master.document_date, errors="coerce")
legals = pd.read_csv(D + "deeds/deeds_legals.csv", dtype=ID, usecols=["document_id", "borough", "block", "lot"])
nlots = legals.groupby("document_id").size().rename("n_lots")
parties = pd.read_csv(D + "deeds/deeds_parties.csv", dtype=ID, usecols=["document_id", "party_type", "name"])
parties = parties[parties.party_type.isin([1, 2])]
nm = parties.name.fillna("").str.upper()
flags = {"bank": r"BANK|MORTGAGE|FEDERAL NATIONAL|FANNIE|FREDDIE|\bN\.A\.|LOAN|SECRETARY OF HOUSING|\bHUD\b",
         "govt": r"CITY OF NEW YORK|\bHPD\b|HOUSING PRESERVATION|HOUSING DEVELOPMENT|STATE OF NEW YORK",
         "estate": r"\bESTATE\b|EXECUT|ADMINISTRAT|REFEREE|\bHEIRS?\b"}
for k, pat in flags.items():
    parties[k] = nm.str.contains(pat, regex=True)
entity = nm.str.contains(r"\bLLC\b|\bINC\b|CORP|\bLP\b|TRUST|BANK|\bCO\b|ASSOC", regex=True)
parties["surname"] = nm.str.split(",").str[0].str.strip().where(~entity & nm.str.contains(","))
pf = parties.groupby(["document_id", "party_type"])[list(flags)].any().unstack(fill_value=False)
pf.columns = [f"{'seller' if t == 1 else 'buyer'}_{k}" for k, t in pf.columns]
sur = parties.dropna(subset=["surname"]).groupby(["document_id", "party_type"]).surname.agg(set).unstack()
fam = sur.dropna().apply(lambda r: bool(r[1] & r[2]), axis=1).rename("same_surname")
deeds = (master.set_index("document_id").join(nlots).join(pf).join(fam)
         .join(legals.drop_duplicates("document_id").set_index("document_id")))
deeds = deeds.dropna(subset=["document_date", "borough"])
deeds = deeds.sort_values("document_amt", ascending=False).drop_duplicates(["borough", "block", "lot", "document_date"])
deeds[["borough", "block", "lot"]] = deeds[["borough", "block", "lot"]].astype(int)
s = s.merge(deeds.rename(columns={"document_date": "date"})[
    ["borough", "block", "lot", "date", "doc_type", "document_amt", "percent_trans", "n_lots", "same_surname"]
    + list(pf.columns)], on=["borough", "block", "lot", "date"], how="left")
s["acris_match"] = s.doc_type.notna()
s["acris_flag"] = s.acris_match & (
    ~s.doc_type.isin(["DEED", "DEEDO", "RPTT", "RPTT&RET"]) |  # RPTT: Staten Island transfer-tax filing, its stand-in for a deed
     s.percent_trans.between(0.01, 99.99) | (s.n_lots > 1)
    | s.seller_bank.eq(True) | s.seller_govt.eq(True) | s.buyer_govt.eq(True)
    | s.buyer_bank.eq(True) | s.same_surname.eq(True))  # percent 0 = not stated; estate sales price normally
print("ACRIS matched:", s.acris_match.mean().round(3), "| flagged:", s.acris_flag.mean().round(3))
print("ACRIS matched by borough:", s.groupby("borough").acris_match.mean().round(3).to_dict())

# ---------- ZHVI panel, lag 2 months ----------
z = pd.read_csv(D + "zillow/home_value_index.csv", dtype={"RegionName": str})
z = z[(z.State == "NY") & z.CountyName.isin(["New York County", "Bronx County", "Kings County", "Queens County", "Richmond County"])]
zl = z.melt(id_vars=["home_type", "RegionName"], value_vars=[c for c in z.columns if c[:2] == "20"],
            var_name="month", value_name="zhvi").dropna()
zl["m"] = pd.to_datetime(zl.month).dt.to_period("M")
zp = zl.pivot_table(index=["RegionName", "m"], columns="home_type", values="zhvi").reset_index().rename(columns={"RegionName": "zip"})
zp.to_parquet(OUT + "zhvi.parquet")


def zhvi_lookup(df, month_col):
    """log ZHVI for each row's zip, kind and month; fallback condo/sfr -> sfrcondo -> borough median."""
    j = df[["zip", month_col, "kind", "borough"]].merge(zp, left_on=["zip", month_col], right_on=["zip", "m"], how="left")
    v = np.where(j.kind == "sfr", j.sfr.fillna(j.sfrcondo), j.condo.fillna(j.sfrcondo))
    v = pd.Series(np.log(v), index=df.index)
    return v.fillna(v.groupby([df.borough, df[month_col]]).transform("median"))


s["m_lag"] = s.m - 2
s["log_zhvi"] = zhvi_lookup(s, "m_lag")
s["rel"] = s.y - s.log_zhvi

# ---------- PLUTO ----------
pcols = ["borocode", "Tax block", "Tax lot", "BBL", "address", "bldgarea", "lotarea", "numfloors", "unitsres", "unitstotal",
         "yearbuilt", "yearalter1", "yearalter2", "builtfar", "residfar", "lotfront", "lotdepth", "bldgfront", "bldgdepth",
         "proxcode", "bsmtcode", "latitude", "longitude", "bldgclass", "zonedist1", "community board", "histdist"]
p = pd.read_csv(D + "pluto/pluto.csv", thousands=",", low_memory=False, usecols=pcols)
p["histdist"] = p.histdist.notna().astype(int)
p["addr_n"] = norm_street(p.address)
pf_cols = [c for c in pcols if c not in ["borocode", "Tax block", "Tax lot", "BBL", "address"]]
# non-condo: BBL
s = s.merge(p[["BBL"] + pf_cols], left_on="bbl", right_on="BBL", how="left")
# condo: billing lot (>= 7501) in the same block, matched on address, else the block's largest billing lot
bill = p[p["Tax lot"] >= 7501].sort_values("unitsres", ascending=False)
s["addr_n"] = (s.house.fillna("") + " " + s.street_n).str.strip()
c_idx = s.index[(s.kind == "condo") | s.BBL.isna()]
by_addr = s.loc[c_idx, ["borough", "block", "addr_n"]].reset_index().merge(
    bill.drop_duplicates(["borocode", "Tax block", "addr_n"]), left_on=["borough", "block", "addr_n"],
    right_on=["borocode", "Tax block", "addr_n"]).set_index("index")
by_block = s.loc[c_idx, ["borough", "block"]].reset_index().merge(
    bill.drop_duplicates(["borocode", "Tax block"]), left_on=["borough", "block"],
    right_on=["borocode", "Tax block"]).set_index("index")
fill = by_addr[pf_cols].combine_first(by_block[pf_cols])
s.loc[fill.index, pf_cols] = fill
s["pluto_bbl"] = s.BBL.combine_first(by_addr.BBL.combine_first(by_block.BBL).reindex(s.index))
blk = p.groupby(["borocode", "Tax block"])[["latitude", "longitude"]].mean()
bl = s[["borough", "block"]].join(blk, on=["borough", "block"])
s["latitude"] = s.latitude.fillna(bl.latitude)
s["longitude"] = s.longitude.fillna(bl.longitude)
# building did not exist yet, or was altered after the sale
future = s.yearbuilt > s.date.dt.year
s.loc[future, ["bldgarea", "numfloors", "unitsres", "unitstotal", "builtfar", "bldgfront", "bldgdepth", "yearbuilt"]] = np.nan
for c in ["yearalter1", "yearalter2"]:
    s[c] = s[c].where((s[c] > 0) & (s[c] <= s.date.dt.year))
s["years_since_alter"] = s.date.dt.year - s[["yearalter1", "yearalter2"]].max(axis=1)
print("PLUTO matched by kind:", s.groupby("kind").bldgarea.apply(lambda x: x.notna().mean()).round(3).to_dict())

# ---------- Realtor crosswalk by address (no price used) ----------
r = pd.read_csv(D + "realtor/nyc_listings.csv", low_memory=False,
                usecols=["property_id", "street", "unit", "zip_code", "beds", "full_baths", "half_baths", "sqft",
                         "lot_sqft", "stories", "hoa_fee", "year_built", "style", "latitude", "longitude", "status",
                         "sold_price", "last_sold_date"])
r = r[r.zip_code.notna()].copy()
r["zip"] = r.zip_code.astype(int).astype(str)
r["house"] = r.street.fillna("").str.extract(r"^([\d-]+[A-Za-z]?)\s")[0].str.upper()
r["street_n"] = norm_street(r.street.fillna("").str.replace(r"^[\d-]+[A-Za-z]?\s+", "", regex=True))
r["unit_n"] = norm_unit(r.unit)
r[["sqft", "lot_sqft", "stories"]] = r[["sqft", "lot_sqft", "stories"]].replace(0, np.nan)
r.loc[r.beds > 15, "beds"] = np.nan
r.loc[r.full_baths > 10, "full_baths"] = np.nan
r.loc[r.hoa_fee > 20_000, "hoa_fee"] = np.nan
r.loc[(r.sqft > 30_000) & (r.unit_n != ""), "sqft"] = np.nan
r["key"] = r.zip + "|" + r.house.fillna("") + "|" + r.street_n + "|" + r.unit_n
r = r.dropna(subset=["house"]).sort_values("status").drop_duplicates("key")  # one row per address+unit
s["key"] = s.zip + "|" + s.house.fillna("") + "|" + s.street_n + "|" + s.unit_n
rcols = ["beds", "full_baths", "half_baths", "sqft", "lot_sqft", "stories", "hoa_fee", "year_built"]
s = s.merge(r.set_index("key")[rcols + ["sold_price", "last_sold_date"]].add_prefix("r_"), left_on="key", right_index=True, how="left")
s["realtor_match"] = s.r_beds.notna() | s.r_sqft.notna() | s.r_sold_price.notna()
print("Realtor matched by kind (all years):", s.groupby("kind").realtor_match.mean().round(3).to_dict())
print("Realtor matched 2017+:", s.loc[s.date >= "2017", "realtor_match"].mean().round(3))
# precision check: where Realtor's sale is within 45 days of the DOF sale, do prices agree?
near = s[(s.r_last_sold_date.notna()) & ((pd.to_datetime(s.r_last_sold_date) - s.date).dt.days.abs() <= 45)]
print("crosswalk precision (same-sale price agrees within 1%):", (np.abs(near.r_sold_price / near.sale_price - 1) < 0.01).mean().round(3), "n =", len(near))
s = s.drop(columns=["r_sold_price", "r_last_sold_date"])  # leak: never kept

# ---------- DOF assessment rolls ----------
ROLL = OUT + "roll.parquet"
if not Path(ROLL).exists():
    import pyarrow as pa, pyarrow.csv as pv
    f = D + "dof_assessments/roll_fy2009_2027_combined.csv"
    names = pd.read_csv(f, nrows=0).columns
    cols = ["boro", "block", "lot", "ease", "fy", "gross_sqft", "uaf_bldg", "asm_comint_bldg", "finmkttot", "condo_number"]
    rd = pv.open_csv(f, read_options=pv.ReadOptions(block_size=1 << 26),
                     convert_options=pv.ConvertOptions(column_types={c: pa.string() for c in names}, include_columns=cols))
    parts = []
    for b in rd:
        d = b.to_pandas()
        d = d[d.ease == ""].drop(columns="ease").apply(pd.to_numeric, errors="coerce")
        pos = lambda x: x.where(x > 0)
        parts.append(pd.DataFrame({
            "bbl": d.boro * 1_000_000_000 + d.block * 10_000 + d.lot, "fy": d.fy,
            "sqft": pos(d.gross_sqft), "mv": pos(d.finmkttot),
            "share": pos(d.uaf_bldg.where(d.fy >= 2020, d.asm_comint_bldg * 100)),  # old layout: fraction -> percent
            "condo": (d.boro * 10_000_000 + d.condo_number).where(d.condo_number > 0)}))
    roll = pd.concat(parts, ignore_index=True).dropna(subset=["bbl"]).astype({"bbl": "int64", "fy": "int16"})
    roll = roll.drop_duplicates(["bbl", "fy"])
    g = roll.groupby(["condo", "fy"])
    roll["share_rank"] = g.share.rank(pct=True)  # unit's size rank within its condo building that year
    roll["condo_units"] = g.bbl.transform("size")
    roll.astype({c: "float32" for c in ["sqft", "mv", "share", "share_rank", "condo_units"]}).to_parquet(ROLL)
roll = pd.read_parquet(ROLL)
roll = roll[roll.bbl.isin(s.bbl.unique())]
roll[["bbl", "fy", "mv"]].dropna().to_parquet(OUT + "roll_mv.parquet")  # dated value: joined in lib.add_features
# static unit size and share: the nearest roll at or before the sale's fiscal year, else the first later one
# (a unit's size changes in 0.5% of year-to-year pairs, so a later roll is safe for size, unlike value)
st = roll.dropna(subset=["sqft"]).sort_values("fy")[["bbl", "fy", "sqft", "share", "share_rank", "condo_units"]]
s["fy_sale"] = (s.date.dt.year + (s.date.dt.month >= 6)).astype("int16")
q = s[["bbl", "fy_sale"]].reset_index().sort_values("fy_sale")
back = pd.merge_asof(q, st.rename(columns={"fy": "fy_sale"}), on="fy_sale", by="bbl", direction="backward").set_index("index")
fwd = pd.merge_asof(q, st.rename(columns={"fy": "fy_sale"}), on="fy_sale", by="bbl", direction="forward").set_index("index")
static = back.drop(columns=["bbl", "fy_sale"]).combine_first(fwd.drop(columns=["bbl", "fy_sale"])).reindex(s.index)
s["roll_log_sqft"] = np.log(static.sqft)
s["roll_share"] = static.share
s["roll_share_rank"] = static.share_rank
s["roll_condo_units"] = static.condo_units
print("roll unit size by kind:", s.groupby("kind").roll_log_sqft.apply(lambda x: x.notna().mean()).round(3).to_dict())

s = s.drop(columns=["BBL"]).reset_index(drop=True)
s.to_parquet(OUT + "table.parquet")
print("saved", s.shape)
