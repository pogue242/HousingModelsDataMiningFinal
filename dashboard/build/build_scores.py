import gc
import json
import os
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import names
import sources as S

OUT = str(S.DATA)
MREP = str(S.MONTHLY)
NA16 = -32768
LAGS = 13
Z = "preds_zip_all_all_12m_"
ZR = "preds_zip_all_raw_all_12m_"

G_MAIN, G_NAT, G_ONE, G_TS, G_BASE = "main", "national", "single", "timeseries", "baseline"
NATCOMBO = "Averaged national + main model"
ZIP_PUB = [
    ("natcombo", NATCOMBO, Z + "national", "p_nat_combo", G_NAT,
     "The main model's local part with a national part that averages the AR and an economy model."),
    ("nosplit", "No split: ridge + LightGBM (61 columns)", Z + "train_all_nosplit61", "p_ridge+lgbm", G_ONE,
     "Ridge and LightGBM on the full change, averaged, with no separate national part."),
    ("main", "Main model (134 columns)", Z + "train_all_long", "p_ar+ens_xs", G_MAIN,
     "National trend + the average of three local models (two LightGBM, one ridge), 134 columns."),
    ("main61", "Main model, 61 columns", Z + "train_all_cols61", "p_ar+ens_xs", G_MAIN, "The main model on the 61 columns kept by the column review."),
    ("lgbm_rel", "National trend + one LightGBM", Z + "train_all_long", "p_ar+lgbm_rel", G_MAIN, "The national trend plus one LightGBM local model."),
    ("ar_ridge", "National trend + ridge regression", Z + "train_all_long", "p_ar+ridge_xs", G_MAIN, "The national trend plus a ridge local model."),
    ("ar", "National trend only", Z + "train_all_long", "p_ar", G_NAT, "A regression on recent 1, 3 and 12-month changes."),
    ("lgbm", "LightGBM alone", Z + "train_all_long", "p_lgbm", G_ONE, "One LightGBM on every column, no national part."),
    ("arima", "ARIMA per zip", Z + "arima", "p_arima110", G_TS, "An ARIMA(1,1,0) fitted to each zip's own monthly history."),
    ("mom", "Momentum: repeat the last 12 months", Z + "train_all_long", "p_momentum", G_BASE, "Next year's change equals last year's."),
    ("mean", "Training average", Z + "train_all_long", "p_mean", G_BASE, "The average change in the training years, for every zip."),
    ("zero", "Always 0%", Z + "train_all_long", "p_zero", G_BASE, "No change at all."),
]
ZIP_RAW = [
    ("natcombo_raw", NATCOMBO + ", unsmoothed", ZR + "national", "p_nat_combo", G_NAT, "Trained on the unsmoothed index."),
    ("main_raw", "Main model trained on the unsmoothed index (134 columns)", ZR + "train_all_raw134", "p_ar+ens_xs", G_MAIN, "Target and price-trend columns from the unsmoothed index."),
    ("main61_raw", "Main model trained on the unsmoothed index, 61 columns", ZR + "train_all_raw61", "p_ar+ens_xs", G_MAIN, "The same on 61 columns."),
    ("main", "Main model trained on the published index", Z + "train_all_long", "p_ar+ens_xs", G_MAIN, "The published-index main model, scored on the unsmoothed index."),
    ("lgbm_rel_raw", "National trend + one LightGBM, unsmoothed", ZR + "train_all_raw134", "p_ar+lgbm_rel", G_MAIN, "Trained on the unsmoothed index."),
    ("ar_raw", "National trend only, unsmoothed", ZR + "train_all_raw134", "p_ar", G_NAT, "Trained on the unsmoothed index."),
    ("sarima", "Seasonal ARIMA per zip", ZR + "arima", "p_sarima", G_TS, "A seasonal ARIMA(1,1,0)(1,0,0)12 fitted to each zip's unsmoothed history."),
    ("arima_raw", "ARIMA per zip, unsmoothed", ZR + "arima", "p_arima110", G_TS, "ARIMA(1,1,0) on each zip's unsmoothed history (no seasonal part)."),
    ("sarimax", "SARIMAX per zip", ZR + "arima", "p_sarimax", G_TS,
     "Seasonal ARIMA plus mortgage rate, unemployment and county jobs; it carries the 2020 unemployment jump forward and forecasts a crash."),
    ("mom_raw", "Momentum on the unsmoothed index", ZR + "train_all_raw134", "p_momentum", G_BASE, "Last 12 months of the unsmoothed index repeat."),
    ("mean_raw", "Training average, unsmoothed", ZR + "train_all_raw134", "p_mean", G_BASE, "The average unsmoothed change in the training years."),
    ("zero", "Always 0%", Z + "train_all_long", "p_zero", G_BASE, "No change at all."),
]
LEVEL_FILE = {"metro": ("metro", "train_all_fixed"), "county": ("county", "train_all_fixed"), "city": ("city_all", "train_all_long")}
FIELDS = ["rmse", "nat", "loc", "lag", "corr0", "n"]
SERIES = {"sfr": "single-family home values", "condo": "condo values", "rent": "rent"}
PUB = "Scored against the published Zillow index (smoothed)"


def main61(level, series):
    f = f"preds_{level}_{series}_12m_train_all_cols61"
    if not os.path.exists(os.path.join(MREP, f + ".parquet")):
        return []
    return [("main61", "Main model, 61 columns", f, "p_ar+ens_xs", G_MAIN, "The main model on the 61-column list carried to this dataset.")]


def series_specs(level, series, ref):
    b = f"preds_{level}_{series}_12m_"
    return main61(level, series) + [
        ("main", "Main model", b + ref, "p_ar+ens_xs", G_MAIN, "National trend + the average of the local models."),
        ("lgbm_rel", "National trend + one LightGBM", b + ref, "p_ar+lgbm_rel", G_MAIN, "The national trend plus one LightGBM local model."),
        ("ar", "National trend only", b + ref, "p_ar", G_NAT, "A regression on recent 1, 3 and 12-month changes."),
        ("lgbm", "LightGBM alone", b + ref, "p_lgbm", G_ONE, "One LightGBM on every column, no national part."),
        ("mom", "Momentum: repeat the last 12 months", b + ref, "p_momentum", G_BASE, "Next year's change equals last year's."),
        ("zero", "Always 0%", b + ref, "p_zero", G_BASE, "No change at all.")]


def series_views(level, ref):
    return [(s, f"Predicting {w} (scored against that index)", series_specs(level, s, ref), f"preds_{level}_{s}_12m_{ref}", "main",
             f"y_{s}_12m") for s, w in SERIES.items() if os.path.exists(os.path.join(MREP, f"preds_{level}_{s}_12m_{ref}.parquet"))]


def models_for(level):
    if level == "zip":
        return [("published", PUB, ZIP_PUB, Z + "train_all_long", "main"),
                ("unsmoothed", "Scored against Zillow's unsmoothed index", ZIP_RAW, ZR + "train_all_raw134", "main_raw")] \
            + series_views("zip_all", "train_all_long")
    f, ref = LEVEL_FILE[level]
    path = os.path.join(MREP, f"preds_{f}_all_12m_{ref}.parquet")
    out = []
    for col in pq.read_schema(path).names:
        nm = names.model_name(col)
        if nm is None:
            continue
        k, n, s, d = nm
        grp = {"main": G_MAIN, "lgbm_rel": G_MAIN, "ar_ridge": G_MAIN, "ar": G_NAT, "mom": G_BASE, "mean": G_BASE, "zero": G_BASE}.get(k, G_ONE)
        out.append((k, n, path, col, grp, d))
    return [("published", PUB, main61(f, "all") + out, path, "main")] + series_views(f, ref)


def read(path, cols, level):
    if not path.endswith(".parquet"):
        path = os.path.join(MREP, path + ".parquet")
    return pd.read_parquet(path, columns=["date", "RegionID"] + cols)


def grid(d, col, pos, ti, T):
    G = np.full((len(pos), T), np.nan, dtype="float32")
    t = d["date"].map(ti)
    ok = t.notna().to_numpy() & d["RegionID"].isin(pos.index).to_numpy() & d[col].notna().to_numpy()
    G[pos.loc[d["RegionID"][ok]].to_numpy(), t[ok].astype(int).to_numpy()] = d[col].to_numpy()[ok]
    return G


def nanmean0(A, W):
    s = np.where(W, A, 0).sum(0)
    c = W.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return s / c, c


def rowcorr(A, B, W):
    n = W.sum(1)
    a = np.where(W, A, 0.0); b = np.where(W, B, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        ma, mb = a.sum(1) / n, b.sum(1) / n
        da = np.where(W, A - ma[:, None], 0.0); db = np.where(W, B - mb[:, None], 0.0)
        r = (da * db).sum(1) / np.sqrt((da * da).sum(1) * (db * db).sum(1))
    r[n < 24] = np.nan
    return r


def corr1(a, b):
    a = a - a.mean(); b = b - b.mean()
    den = np.sqrt(np.sum(a * a) * np.sum(b * b))
    return float(np.sum(a * b) / den) if den > 0 else np.nan


def dm_t(d):
    s = d - d.mean()
    n = len(s)
    v = np.sum(s * s) / n
    for k in range(1, 13):
        v += 2 * (1 - k / 13) * np.sum(s[k:] * s[:-k]) / n
    return float(d.mean() / np.sqrt(v / n))


def r4(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 5)


def run_view(level, vkey, vname, specs, ybase, ref, reg, months, ycol="y_all_12m"):
    ids = reg["id"]
    pos = pd.Series(np.arange(len(ids)), index=ids)
    st = np.array(reg["state"])
    yd = read(ybase, [ycol], level).rename(columns={ycol: "y_all_12m"})
    yd["date"] = yd["date"].dt.strftime("%Y-%m-%d")
    tmonths = sorted(set(yd["date"]) & set(months))
    ti = {m: i for i, m in enumerate(tmonths)}
    T = len(tmonths)
    Y = grid(yd, "y_all_12m", pos, ti, T)
    del yd
    P, cache = {}, {}
    for key, name, f, col, grp, desc in specs:
        path = f if f.endswith(".parquet") else os.path.join(MREP, f + ".parquet")
        if not os.path.exists(path) or col not in pq.read_schema(path).names:
            print(f"  {level}/{vkey}: skip {key} ({os.path.basename(path)}:{col} missing)")
            continue
        if (path, col) not in cache:
            d = read(path, [col], level)
            d["date"] = d["date"].dt.strftime("%Y-%m-%d")
            cache[(path, col)] = grid(d, col, pos, ti, T)
            del d
        P[key] = cache[(path, col)]
    del cache
    gc.collect()
    keys = [s[0] for s in specs if s[0] in P]
    C = np.isfinite(Y)
    for k in keys:
        C &= np.isfinite(P[k])
    nrows = int(C.sum())
    years = sorted({int(m[:4]) for j, m in enumerate(tmonths) if C[:, j].any()})
    yr = np.array([int(m[:4]) for m in tmonths])
    have_t = C.any(0)
    ny, cnt = nanmean0(Y, C)
    ref_e2 = None
    res = {"key": vkey, "name": vname, "rows": nrows, "areas": int(C.any(1).sum()), "years": years,
           "months": [m for m, h in zip(tmonths, have_t) if h], "actualNat": [r4(v) for v in ny[have_t]],
           "models": [], "states": {}}
    A = np.full((len(keys), len(FIELDS) + len(years), len(ids)), NA16, dtype="int16")
    states = sorted(set(st[C.any(1)]))
    stmask = {s: (st == s) for s in states}
    for mi_, k in enumerate(keys):
        p = P[k]
        npred, _ = nanmean0(p, C)
        e = np.where(C, p - Y, np.nan)
        e2 = e * e
        nat_e = (npred - ny)
        loc = e - nat_e[None, :]
        rmse = np.sqrt(np.nanmean(e2))
        natm = np.sqrt(np.nanmean(nat_e[have_t] ** 2))
        ly = np.where(C, Y - ny[None, :], np.nan); lp = np.where(C, p - npred[None, :], np.nan)
        skill = 1 - np.nansum((ly - lp) ** 2) / np.nansum(ly ** 2)
        npv, nyv = npred[have_t], ny[have_t]
        curve = []
        for s in range(LAGS):
            a, b = npv[s:], nyv[:len(nyv) - s]
            curve.append(corr1(a, b) if len(a) > 12 else np.nan)
        lag = int(np.nanargmax(curve)) if np.isfinite(curve).any() else None
        mloss = np.nanmean(e2, axis=0)[have_t]
        if k == ref:
            ref_e2 = mloss
        by = {}
        for y in years:
            w = yr == y
            by[y] = np.sqrt(np.nanmean(e2[:, w])) if np.isfinite(e2[:, w]).any() else np.nan
        spec = next(s for s in specs if s[0] == k)
        res["models"].append({"key": k, "name": spec[1], "group": spec[4], "desc": spec[5],
                              "rmse": r4(rmse), "nat": r4(natm), "loc": r4(np.sqrt(np.nanmean(loc ** 2))), "skill": r4(skill),
                              "lag": lag, "corr0": r4(curve[0]), "curve": [r4(c) for c in curve],
                              "byYear": [r4(by[y]) for y in years], "natPred": [r4(v) for v in npv], "_mloss": mloss})
        for s in states:
            W = stmask[s]
            es, ls = e2[W], loc[W]
            if not np.isfinite(es).any():
                continue
            natpart = np.where(C[W], nat_e[None, :], np.nan)
            row = [r4(np.sqrt(np.nanmean(es))), r4(np.sqrt(np.nanmean(natpart ** 2))), r4(np.sqrt(np.nanmean(ls ** 2)))]
            row += [r4(np.sqrt(np.nanmean(es[:, yr == y]))) if np.isfinite(es[:, yr == y]).any() else None for y in years]
            res["states"].setdefault(s, {})[k] = row
        n = C.sum(1)
        with np.errstate(invalid="ignore"):
            ar = np.sqrt(np.nanmean(e2, 1))
            an = np.sqrt(np.nanmean(np.where(C, nat_e[None, :], np.nan) ** 2, 1))
            al = np.sqrt(np.nanmean(loc ** 2, 1))
        corrs = np.full((LAGS, len(ids)), np.nan)
        for s in range(LAGS):
            Wk = C[:, s:] & C[:, :T - s]
            corrs[s] = rowcorr(p[:, s:], Y[:, :T - s], Wk)
        ok = np.isfinite(corrs).all(0)
        alag = np.where(ok, np.argmax(np.where(np.isfinite(corrs), corrs, -9), 0), -1)
        cols = [ar * 10000, an * 10000, al * 10000, alag.astype(float), corrs[0] * 10000, n.astype(float)]
        for y in years:
            with np.errstate(invalid="ignore"):
                cols.append(np.sqrt(np.nanmean(e2[:, yr == y], 1)) * 10000)
        for f_, v in enumerate(cols):
            v = np.where(np.isfinite(v) & (n > 0), np.clip(np.round(v), -32767, 32767), NA16)
            if f_ == 3:
                v = np.where(alag < 0, NA16, v)
            A[mi_, f_] = v.astype("int16")
        del e, e2, loc, ly, lp
        gc.collect()
    if ref_e2 is not None:
        for m in res["models"]:
            m["dm"] = None if m["key"] == ref else r4(dm_t(m["_mloss"] - ref_e2))
    for m in res["models"]:
        m.pop("_mloss")
    res["ref"] = ref
    print(f"  {level}/{vkey}: {len(keys)} models on {nrows:,} identical area-months, {res['areas']:,} areas, years {years[0]}-{years[-1]}; "
          + ", ".join(f"{m['key']} {100 * m['rmse']:.2f}" for m in sorted(res["models"], key=lambda m: m["rmse"])[:4]))
    return res, A


def main(levels):
    meta = json.load(open(os.path.join(OUT, "meta.json")))
    months = meta["months"]
    meta.setdefault("scores", {})
    for lv in levels:
        reg = json.load(open(os.path.join(OUT, f"regions_{lv}.json")))
        views, arrays = [], []
        for vkey, vname, specs, ybase, ref, *yc in models_for(lv):
            for win, ms in (("", [m for m in months if m >= "2014"]), ("_t22", [m for m in months if m >= "2022"])):
                r, A = run_view(lv, vkey + win, vname, specs, ybase, ref, reg, ms, *yc)
                r["base"], r["window"] = vkey, ("2022-2025" if win else "all")
                views.append(r); arrays.append(A)
                gc.collect()
        for ch in meta["levels"][lv]["chunks"]:
            s0, n = ch["start"], ch["n"]
            buf = b"".join(np.ascontiguousarray(A[:, :, s0:s0 + n]).tobytes() for A in arrays)
            open(os.path.join(OUT, f"score_{lv}_{ch['key']}.bin"), "wb").write(buf)
        json.dump({"fields": FIELDS, "views": views}, open(os.path.join(OUT, f"scores_{lv}.json"), "w"), separators=(",", ":"))
        meta["scores"][lv] = [{"key": v["key"], "name": v["name"], "models": len(v["models"]), "fields": len(FIELDS) + len(v["years"])} for v in views]
        del arrays
        gc.collect()
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("metro", "county", "city", "zip"))
