import json

import numpy as np
import pandas as pd

import sources as S


def summ(v):
    v = pd.Series(v, dtype=float).dropna()
    return {"n": int(len(v)), "mean": float(v.mean()), "median": float(v.median()), "sd": float(v.std()),
            "p10": float(v.quantile(0.10)), "p90": float(v.quantile(0.90)), "min": float(v.min()),
            "max": float(v.max()), "skew": float(v.skew())}


def zwide(name):
    d = pd.read_csv(S.raw("zillow") / name, dtype={"RegionName": str})
    return d, [c for c in d.columns if c[:2] in ("19", "20")]


def chg12(d, months):
    a = np.log(d[months].to_numpy(dtype=float))
    return 100 * (a[:, 12:] - a[:, :-12]), months[12:]


def zillow(ST):
    za, mz = zwide("Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv")
    ca, cm = chg12(za, mz)
    flat = ca[~np.isnan(ca)]
    med = np.nanmedian(ca, axis=0)
    ST["zhvi"] = {
        "zips": int(za.shape[0]), "months": len(mz), "first": mz[0][:7], "last": mz[-1][:7],
        "filled": float(np.isfinite(za[mz].to_numpy(float)).mean()),
        "value_latest": summ(za[mz[-1]]), "chg12": summ(flat), "chg12_share_neg": float((flat < 0).mean()),
        "chg12_latest": summ(ca[:, -1]), "chg12_latest_share_neg": float((ca[:, -1][~np.isnan(ca[:, -1])] < 0).mean()),
        "worst_month_median": [cm[int(np.nanargmin(med))][:7], float(np.nanmin(med))],
        "best_month_median": [cm[int(np.nanargmax(med))][:7], float(np.nanmax(med))],
        "states": int(za["State"].nunique()),
    }
    types = {}
    for k, f in [("All homes", None), ("Single-family", "Zip_zhvi_uc_sfr_tier_0.33_0.67_sm_sa_month.csv"),
                 ("Condo / co-op", "Zip_zhvi_uc_condo_tier_0.33_0.67_sm_sa_month.csv")]:
        d, m = (za, mz) if f is None else zwide(f)
        c, _ = chg12(d, m)
        v = c[~np.isnan(c)]
        types[k] = {"zips": int(d.shape[0]), "value_median": float(d[m[-1]].median()), "chg_sd": float(np.std(v)),
                    "chg_median": float(np.median(v)), "share_neg": float((v < 0).mean()),
                    "latest_share_neg": float((c[:, -1][~np.isnan(c[:, -1])] < 0).mean())}
    ST["types"] = types
    zr, mr = zwide("Zip_zori_uc_sfrcondomfr_sm_month.csv")
    cr, crm = chg12(zr, mr)
    rflat = cr[~np.isnan(cr)]
    first_month = zr[mr].notna().idxmax(axis=1)
    both = za[["RegionName", mz[-1]]].merge(zr[["RegionName", mr[-1]]], on="RegionName", suffixes=("_v", "_r")).dropna()
    yld = 100 * 12 * both[mr[-1] + "_r"] / both[mz[-1] + "_v"]
    vz = pd.DataFrame(ca, index=za.RegionName, columns=cm)
    rz = pd.DataFrame(cr, index=zr.RegionName, columns=crm)
    common = vz.loc[vz.index.intersection(rz.index), [c for c in crm if c in cm]]
    pair = pd.DataFrame({"v": common.stack(), "r": rz.loc[common.index, common.columns].stack()}).dropna()
    ST["zori"] = {
        "zips": int(zr.shape[0]), "first": mr[0][:7], "last": mr[-1][:7], "filled": float(np.isfinite(zr[mr].to_numpy(float)).mean()),
        "median_start": str(pd.Series(first_month).sort_values().iloc[len(first_month) // 2])[:7],
        "rent_latest": summ(zr[mr[-1]]), "chg12": summ(rflat), "chg12_share_neg": float((rflat < 0).mean()),
        "yield": summ(yld), "corr_value": float(pair.v.corr(pair.r)), "corr_rows": int(len(pair)),
    }
    head = open(S.raw("zillow") / "Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv", encoding="utf-8").readline().strip().split(",")
    return head, mz


def realtor(ST):
    rd = pd.read_csv(S.raw("realtor") / "RDC_Inventory_Core_Metrics_Zip_History.csv",
                     usecols=["month_date_yyyymm", "postal_code", "median_listing_price", "active_listing_count",
                              "median_days_on_market", "price_reduced_share", "new_listing_count", "pending_ratio"],
                     dtype={"postal_code": str}, low_memory=False)
    for c in rd.columns[2:]:
        rd[c] = pd.to_numeric(rd[c], errors="coerce")
    ym = rd["month_date_yyyymm"].astype(int)
    lastyr = rd[ym > ym.max() - 100]
    ST["realtor"] = {
        "rows": int(len(rd)), "zips": int(rd.postal_code.nunique()), "first": str(ym.min()), "last": str(ym.max()),
        "lastyr_rows": int(len(lastyr)),
        **{c: summ(lastyr[c]) for c in ["median_listing_price", "active_listing_count", "median_days_on_market",
                                        "price_reduced_share", "new_listing_count"]},
        "missing_dom": float(rd.median_days_on_market.isna().mean()),
        "dom_by_year": {str(y): float(v) for y, v in rd.groupby(ym // 100)["median_days_on_market"].median().items()},
        "cut_by_year": {str(y): float(v) for y, v in rd.groupby(ym // 100)["price_reduced_share"].median().items()},
    }


def fred(ST):
    fr = {}
    for sid in ["MORTGAGE30US", "DGS10", "CPIAUCSL", "UNRATE", "WPU081", "PERMIT"]:
        s = pd.read_csv(S.raw("fred") / f"{sid}.csv", index_col=0, parse_dates=True).iloc[:, 0]
        fr[sid] = pd.to_numeric(s, errors="coerce").resample("MS").mean()
    mon = pd.DataFrame(fr)
    mon["CPI_YOY"] = 100 * np.log(mon["CPIAUCSL"]).diff(12)
    mon["LUMBER_YOY"] = 100 * np.log(mon["WPU081"]).diff(12)
    mon = mon[mon.index >= "2000-01-01"]
    out = {}
    for k, lab in [("MORTGAGE30US", "30-year mortgage rate (%)"), ("DGS10", "10-year Treasury (%)"),
                   ("CPI_YOY", "Inflation, CPI (% a year)"), ("UNRATE", "Unemployment (%)"),
                   ("LUMBER_YOY", "Lumber prices (% a year)"), ("PERMIT", "Building permits (k a year)")]:
        s = mon[k].dropna()
        out[k] = {"label": lab, **summ(s), "min_date": f"{s.idxmin():%Y-%m}", "max_date": f"{s.idxmax():%Y-%m}",
                  "latest": float(s.iloc[-1]), "latest_date": f"{s.index[-1]:%Y-%m}"}
    ST["fred"] = out


def permits(ST):
    bp = []
    for f in sorted(S.raw("bps").glob("co*a.txt")):
        d = pd.read_csv(f, skiprows=3, header=None, dtype=str)[[0, 1, 2, 7, 10, 13, 16]]
        d.columns = ["year", "st", "co", "u1", "u2", "u34", "u5"]
        bp.append(d)
    bp = pd.concat(bp)
    for c in ["u1", "u2", "u34", "u5"]:
        bp[c] = pd.to_numeric(bp[c], errors="coerce").fillna(0)
    bp["year"] = bp["year"].astype(int)
    bp["fips"] = bp.st.str.zfill(2) + bp.co.str.zfill(3)
    bp["units"] = bp[["u1", "u2", "u34", "u5"]].sum(axis=1)
    pop = pd.read_csv(S.raw("census_pop") / "co-est2025-alldata.csv", encoding="latin-1", dtype={"STATE": str, "COUNTY": str})
    pop = pop[pop.SUMLEV == 50]
    pop["fips"] = pop.STATE + pop.COUNTY
    b24 = bp[bp.year == 2024].merge(pop[["fips", "POPESTIMATE2024"]], on="fips")
    b24 = b24[b24.POPESTIMATE2024 > 0]
    per1k = 1000 * b24.units / b24.POPESTIMATE2024
    g25 = 100 * np.log(pop.POPESTIMATE2025 / pop.POPESTIMATE2020)
    tot = bp.groupby("year")[["u1", "u5", "units"]].sum()
    ST["permits"] = {
        "rows": int(len(bp)), "counties": int(bp.fips.nunique()), "years": f"{bp.year.min()}-{bp.year.max()}",
        "per1k_2024": summ(per1k), "zero_2024": float((b24.units == 0).mean()),
        "share5_2024": float(b24.u5.sum() / b24.units.sum()), "units_2024": float(b24.units.sum()),
        "u1_peak": [int(tot.u1.idxmax()), float(tot.u1.max())], "u1_2009": float(tot.loc[2009, "u1"]),
        "u1_2024": float(tot.loc[2024, "u1"]), "u5_peak": [int(tot.u5.idxmax()), float(tot.u5.max())],
        "pop_counties": int(len(pop)), "pop_growth_20_25": summ(g25), "pop_share_shrinking": float((g25 < 0).mean()),
        "top_per1k": b24.assign(p=per1k).nlargest(1, "p")[["fips", "p"]].values.tolist(),
    }


def acs(ST):
    a = pd.read_csv(S.raw("acs") / "acs5_zcta_2024.csv", dtype={"zip code tabulation area": str})
    num = a.drop(columns=["zip code tabulation area"]).apply(pd.to_numeric, errors="coerce")
    num = num.where(num > -1e8)
    ok = num[num["pop"] >= 500]
    ST["acs"] = {
        "zctas": int(len(a)), "zctas_500": int(len(ok)), "vintages": "2009-2024 (county), 2011-2024 (zip)",
        "missing_income": float(num.med_income.isna().mean()), "missing_rent": float(num.med_rent.isna().mean()),
        "missing_value": float(num.med_value.isna().mean()),
        "income": summ(ok.med_income), "rent": summ(ok.med_rent), "value": summ(ok.med_value),
        "value_to_income": summ(ok.med_value / ok.med_income), "rent_to_income": summ(100 * 12 * ok.med_rent / ok.med_income),
        "owner_share": summ(100 * ok.owner_occ / ok.occupied), "vacancy": summ(100 * ok.vacant / ok.units),
        "college": summ(100 * (ok.bachelors + ok.masters + ok.prof_deg + ok.doctorate) / ok.pop25),
        "year_built": summ(ok.med_year_built),
    }


def seda(ST):
    sc = pd.read_csv(S.raw("seda") / "seda_county_annual_cs_6.0.csv", usecols=["sedacounty", "year", "subgroup", "gradecenter", "cs_mn_avg_eb"])
    sa = sc[sc.subgroup == "all"]
    s19 = sa[sa.year == 2019].groupby("sedacounty").cs_mn_avg_eb.mean()
    cz, _ = zwide("County_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv")
    cz["fips"] = cz.StateCodeFIPS.astype(int) * 1000 + cz.MunicipalCodeFIPS.astype(int)
    v19 = np.log(cz.set_index("fips")["2019-12-31"])
    j = pd.concat([s19, v19], axis=1, join="inner").dropna()
    ST["seda"] = {
        "rows": int(len(sc)), "rows_all": int(len(sa)), "counties": int(sa.sedacounty.nunique()),
        "years": f"{int(sa.year.min())}-{int(sa.year.max())}", "score_2019": summ(s19),
        "corr_logvalue_2019": float(j.iloc[:, 0].corr(j.iloc[:, 1])), "corr_n": int(len(j)),
        "share_within_half_sd": float((s19.abs() < 0.5).mean()),
    }


def main_model_miss(tag):
    d = pd.read_parquet(S.MONTHLY / f"preds_zip_all_all_12m_{tag}.parquet", columns=["y_all_12m", "p_ar+ens_xs"]).dropna()
    return round(float(100 * np.sqrt(np.mean((d["p_ar+ens_xs"] - d["y_all_12m"]) ** 2))), 2)


def main():
    ST = {}
    head, mz = zillow(ST)
    realtor(ST)
    fred(ST)
    permits(ST)
    acs(ST)
    seda(ST)
    z = ST["zhvi"]
    months = len(mz)
    shape = {"zips": z["zips"], "cols": len(head), "months": months, "place": len(head) - months,
             "long": round(z["zips"] * z["months"] * z["filled"]),
             "miss134": main_model_miss("train_all_long"), "miss61": main_model_miss("train_all_cols61")}
    S.PRES.mkdir(parents=True, exist_ok=True)
    (S.PRES / "pres_public.json").write_text(json.dumps({"eda": ST, "shape": shape}, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    print("pres_public.json", shape)


if __name__ == "__main__":
    main()
