import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import names
import sources as S

OUT = S.DATA
NA8 = -128
G_MAIN, G_COLS = "Main data", "Which columns"
REF = {"zip": ("zip_all", "train_all_long"), "metro": ("metro", "train_all_fixed"),
       "county": ("county", "train_all_fixed"), "city": ("city_all", "train_all_long")}
WHAT = {"zip": "Every zip, monthly", "metro": "Metro model, monthly", "county": "County model, monthly", "city": "City model, monthly"}
TW = {"sfr": ("single-family home values", "Single-family homes", "Zillow's index for single-family houses only (no condos)"),
      "condo": ("condo values", "Condos", "Zillow's index for condos and co-ops only; fewer areas have one"),
      "rent": ("rent", "Rent", "Zillow's typical asking rent (ZORI), which starts in 2015, so it is tested only 2018-2025")}
TARGET_STEM = {"pub": "zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month", "raw": "zhvi_uc_sfrcondo_tier_0.33_0.67_month",
               "sfr": "zhvi_uc_sfr_tier_0.33_0.67_sm_sa_month", "condo": "zhvi_uc_condo_tier_0.33_0.67_sm_sa_month",
               "rent": "zori_uc_sfrcondomfr_sm_month"}


def mf(name, cols=None):
    return (S.MONTHLY / f"preds_{name}.parquet", cols)


def D(key, name, short, files, group, desc, target="pub", star=True):
    return {"key": key, "name": name, "short": short, "files": files, "group": group, "desc": desc, "target": target, "star": star}


def design_list(lv):
    f, ref = REF[lv]
    what = WHAT[lv]
    if lv == "zip":
        out = [D("main", "Every zip, monthly, all 134 columns (the main model's data)", "Every zip, 134 columns",
                 [mf("zip_all_all_12m_train_all_long"), mf("zip_all_all_12m_national", ["p_nat_combo"]),
                  mf("zip_all_all_12m_arima", ["p_arima110"])], G_MAIN,
                 "All ~27,000 zips Zillow covers, one row per zip per month, learning from all 134 columns (own and nearby "
                 "price trends, listings, building, economy, census and schools)."),
               D("cols61", "Every zip, monthly, 61 hand-picked columns", "Every zip, 61 columns",
                 [mf("zip_all_all_12m_train_all_cols61"), mf("zip_all_all_12m_train_all_nosplit61", ["p_ridge+lgbm"])], G_COLS,
                 "Same zips and months, but only the 61 columns a column-by-column review kept (copies and noise removed). "
                 "Includes the 'no split' model that skips the national / local split.")]
    else:
        name = {"metro": ("Metro model, monthly, every month as a row", "Metro model, monthly",
                          "One model for the ~900 metro areas, one row per metro per month, the same kinds of columns as the zip model."),
                "county": ("County model, monthly, every month as a row", "County model, monthly",
                           "One model for the ~3,100 counties, one row per county per month."),
                "city": ("City model, monthly, every month as a row", "City model, monthly",
                         "One model for the ~21,000 cities, one row per city per month, with the county school scores added.")}[lv]
        out = [D("main", name[0], name[1], [mf(f"{f}_all_12m_{ref}")], G_MAIN, name[2], star=lv == "city")]
        if lv != "city":
            out.append(D("cols61", f"{name[1].split(',')[0]}, monthly, 61 columns", f"{name[1].split(',')[0]}, 61 columns",
                         [mf(f"{f}_all_12m_train_all_cols61")], G_COLS,
                         "The 61-column list from the every-zip review, carried over to this level (columns it does not have left out)."))
    for s, (long, short, desc) in TW.items():
        out.append(D(s, f"{what}, predicting {long}", f"{short}: {what.lower()}", [mf(f"{f}_{s}_12m_{ref}")], G_MAIN,
                     f"Predicts {desc}, with the same recipe as the all-homes main model on the current data.", s))
        if lv != "city":
            out.append(D(s + "61", f"{what}, 61 columns, predicting {long}", f"{short}: 61 columns", [mf(f"{f}_{s}_12m_train_all_cols61")],
                         G_COLS, f"Predicts {desc}, using the 61-column list carried over to this level and home type.", s))
    if lv == "zip":
        out.append(D("raw_main", "Every zip, monthly, 134 columns, predicting the unsmoothed index", "Unsmoothed: every zip, 134 columns",
                     [mf("zip_all_raw_all_12m_train_all_raw134"), mf("zip_all_raw_all_12m_national", ["p_nat_combo"]),
                      mf("zip_all_raw_all_12m_arima", ["p_arima110", "p_sarima", "p_sarimax"])], G_MAIN,
                     "The main setup, but the thing predicted (and the price-trend columns) come from Zillow's unsmoothed, "
                     "not seasonally adjusted index, which jumps around more month to month.", "raw"))
        out.append(D("raw61", "Every zip, monthly, 61 columns, predicting the unsmoothed index", "Unsmoothed: 61 columns",
                     [mf("zip_all_raw_all_12m_train_all_raw61")], G_COLS, "The 61-column set on the unsmoothed index.", "raw"))
    return out


def values(level, ids, months, target="pub"):
    d = pd.read_csv(S.zillow(level, TARGET_STEM[target]), dtype={"RegionName": str}).set_index("RegionID").reindex(ids)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.log(d.reindex(columns=months).to_numpy(dtype="float64"))


def to_grid(d, col, pos, mi, M):
    d = d[d["RegionID"].isin(pos.index)]
    m = d["date"].dt.strftime("%Y-%m-%d").map(mi)
    ok = m.notna().to_numpy() & d[col].notna().to_numpy()
    G = np.full((M, len(pos)), np.nan, dtype="float32")
    G[m[ok].astype(int).to_numpy(), pos.loc[d["RegionID"][ok]].to_numpy()] = d[col].to_numpy()[ok]
    return G


def stats(F, Y, mask=None):
    ok = np.isfinite(F) & np.isfinite(Y)
    if mask is not None:
        ok &= mask
    n = ok.sum(axis=1)
    F64, Y64 = np.where(ok, F, 0).astype("float64"), np.where(ok, Y, 0).astype("float64")
    with np.errstate(invalid="ignore", divide="ignore"):
        pf = np.where(n > 0, F64.sum(axis=1) / np.maximum(n, 1), np.nan)
        pa = np.where(n > 0, Y64.sum(axis=1) / np.maximum(n, 1), np.nan)
        rm = np.where(n > 0, np.sqrt(((F64 - Y64) ** 2).sum(axis=1) / np.maximum(n, 1)), np.nan)
    return pf, pa, rm, n


def pooled(F, Y, ok):
    if not ok.any():
        return {"rmse": None, "bias": None, "dir": None, "n": 0}
    f, y = F[ok].astype("float64"), Y[ok].astype("float64")
    return {"rmse": float(np.sqrt(np.mean((f - y) ** 2))), "bias": float(np.mean(f - y)),
            "dir": float(np.mean(np.sign(f) == np.sign(y))), "n": int(ok.sum())}


def r5(a):
    return [None if not np.isfinite(x) else round(float(x), 5) for x in a]


def design_grids(files, pos, mi, M, pending):
    out = {}
    for fi, (path, cols) in enumerate(files):
        if not path.exists():
            if fi == 0:
                return None
            print("    missing", path.name)
            continue
        have = pq.read_schema(path).names
        use = [c for c in (cols or have) if c in have and c != "p_momentum" and names.model_name(c)]
        d = pd.read_parquet(path, columns=["date", "RegionID"] + use)
        d = d[d["date"] >= S.TEST_START]
        if fi == 0 and pending is not None:
            pn = pending[pending["date"] > d["date"].max()]
            d = pd.concat([d, pn[[c for c in d.columns if c in pn.columns]]], ignore_index=True)
        for col in use:
            mk = names.model_name(col)[0]
            if mk not in out:
                G = to_grid(d, col, pos, mi, M)
                if np.isfinite(G).any():
                    out[mk] = G
        del d
    return out


def main(levels=("metro", "county", "city", "zip")):
    meta = json.load(open(OUT / "meta.json"))
    months = meta["months"]
    M = len(months)
    mi = {m: i for i, m in enumerate(months)}
    qset = set(meta["quarterFrames"])
    meta["designs"] = {}
    seen = set()
    for lv in levels:
        reg = json.load(open(OUT / f"regions_{lv}.json"))
        ids = reg["id"]
        N = len(ids)
        pos = pd.Series(np.arange(N), index=ids)
        f, ref = REF[lv]
        pf = S.LIVE / f"pending_{f}_all_{ref}.parquet"
        pending = pd.read_parquet(pf) if pf.exists() else None
        YT = {}
        info, main_grids, agg_d, target_of = [], {}, {}, {}
        G0 = None
        for di, dz in enumerate(design_list(lv)):
            tg = dz["target"]
            if tg not in YT:
                V = values(lv, ids, months, tg)
                Y = np.full((M, N), np.nan, dtype="float32"); Y[:M - 12] = (V[:, 12:] - V[:, :-12]).T
                MOM = np.full((M, N), np.nan, dtype="float32"); MOM[12:] = (V[:, 12:] - V[:, :-12]).T
                YT[tg] = (Y, MOM)
                del V
            Yt, MOMt = YT[tg]
            own = tg != "pub"
            grids = design_grids(dz["files"], pos, mi, M, pending if di == 0 else None)
            if not grids or "main" not in grids:
                print("  skip", lv, dz["key"])
                continue
            order = [k for k, *_ in names.MODEL_TYPES if k in grids]
            seen.update(order)
            Gm = grids["main"]
            if G0 is None:
                G0 = Gm
            pm = [int(x) for x in np.where(np.isfinite(Gm).any(axis=1))[0]]
            qpm = [x for x in pm if x in qset]
            S8 = np.stack([grids[k][qpm] for k in order] + ([Yt[qpm]] if own else []))
            np.where(np.isfinite(S8), np.clip(np.round(S8 * 250), -127, 127), NA8).astype("int8").tofile(OUT / f"map_{lv}__{dz['key']}.bin")
            scored = [x for x in pm if np.isfinite(Yt[x]).any() and x < M - 12]
            info.append({"key": dz["key"], "name": dz["name"], "short": dz["short"], "star": dz["star"], "group": dz["group"],
                         "desc": dz["desc"], "target": tg, "ownActual": own, "from": months[pm[0]][:7],
                         "to": months[scored[-1] if scored else pm[-1]][:7], "areas": int(np.isfinite(Gm).any(axis=0).sum()),
                         "quarterOnly": len(qpm) == len(pm), "mapPredMonths": qpm, "models": order})
            main_grids[dz["key"]] = Gm
            target_of[dz["key"]] = tg
            rows = np.isfinite(Gm)
            A = {"models": {}, "pooled": {}, "target": tg}
            A["act"] = stats(Gm, Yt)[1]
            for k in order + ["mom"]:
                Fm = np.where(rows, MOMt, np.nan) if k == "mom" else grids[k]
                p_, _, rm_, _ = stats(Fm, Yt)
                A["models"][k] = {"pred": p_, "rmse": rm_}
                ok = np.isfinite(Fm) & np.isfinite(Yt)
                s = pooled(Fm, Yt, ok)
                both = ok & np.isfinite(G0)
                s.update({"same_n": int(both.sum()), "rmse_same": pooled(Fm, Yt, both)["rmse"],
                          "main_same": pooled(G0, Yt, both)["rmse"], "mom_same": pooled(MOMt, Yt, both)["rmse"]})
                A["pooled"][k] = s
            agg_d[dz["key"]] = A
            print(f"  {lv} {dz['key']}: models {order}, main {A['pooled']['main']['rmse']:.4f}")
            del grids
        keys = [d["key"] for d in info]
        any_m = np.zeros(M, bool)
        for k in keys:
            any_m |= np.isfinite(main_grids[k]).any(axis=1)
        dmonths = [int(x) for x in np.where(any_m)[0]]
        out = {"months": dmonths, "designs": {}, "states": {}}
        for k, A in agg_d.items():
            out["designs"][k] = {"act": r5(A["act"][dmonths]), "pooled": A["pooled"], "target": A["target"],
                                 "models": {mk: {"pred": r5(v["pred"][dmonths]), "rmse": r5(v["rmse"][dmonths])} for mk, v in A["models"].items()}}
        Y, MOM = YT["pub"]
        states = np.array(reg["state"], dtype=object)
        for st in sorted(set(s for s in states if s)):
            msk = (states == st)[None, :]
            o = {}
            for k in keys:
                pf_, pa_, rm_, n_ = stats(main_grids[k], YT[target_of[k]][0], msk)
                if n_.sum():
                    o[k] = {"pred": r5(pf_[dmonths]), "act": r5(pa_[dmonths]), "rmse": r5(rm_[dmonths])}
            pf_, pa_, rm_, n_ = stats(np.where(np.isfinite(G0), MOM, np.nan), Y, msk)
            o["mom"] = {"pred": r5(pf_[dmonths]), "act": r5(pa_[dmonths]), "rmse": r5(rm_[dmonths])}
            out["states"][st] = o
        json.dump(out, open(OUT / f"agg_{lv}.json", "w"), separators=(",", ":"))
        meta["designs"][lv] = {"list": info, "extra": [], "dMonths": dmonths}
        del main_grids, agg_d
    meta["modelTypes"] = [{"key": k, "name": n, "short": s, "desc": d, "family": names.FAMILY[k]}
                          for k, c, n, s, d in names.MODEL_TYPES if k in seen or k == "mom"]
    meta["families"] = [f for f, ks in names.FAMILIES if any(m["family"] == f for m in meta["modelTypes"])]
    json.dump(meta, open(OUT / "meta.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    import sys
    main(tuple(sys.argv[1:]) or ("metro", "county", "city", "zip"))
