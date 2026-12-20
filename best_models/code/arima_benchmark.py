import sys
import numpy as np
import pandas as pd

from paths import LIVE as LIVE_DIR, MONTHLY, PANELS
LIVE = "live" in sys.argv[1:]
SERIES = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("series=")), "all")
sys.argv = [a for a in sys.argv if a != "live" and not a.startswith("series=")]
LEVEL = sys.argv[1] if len(sys.argv) > 1 else "zip_all"
REF = sys.argv[2] if len(sys.argv) > 2 else ("train_all_long" if LEVEL.startswith("zip") else "train_all_fixed")
PARTS = (sorted((PANELS / f"panel_{LEVEL}").glob("part_*.parquet"))
         or [PANELS / f"panel_{LEVEL}.parquet"])
MAIN = MONTHLY / f"preds_{LEVEL}_{SERIES}_12m_{REF}.parquet"
OUT = MONTHLY / f"preds_{LEVEL}_{SERIES}_12m_arima.parquet"
R1, Y = f"{SERIES}_r1", f"y_{SERIES}_12m"
if LIVE:
    MAIN = LIVE_DIR / f"live_{LEVEL}_{SERIES}_{REF}.parquet"
    OUT = LIVE_DIR / f"live_{LEVEL}_arima.parquet"
H, WINDOW = 12, 120
SPECS = {"p_arima110": 1}
if LEVEL.endswith("_raw"):
    SPECS["p_sarima"] = [1, 12, 13]
    SPECS["p_sarimax"] = [1, 12, 13]
SEAS = LEVEL.endswith("_raw")
EXOG = ["mac_mort30_chg12", "mac_unrate_chg12", "job_emp_yoy"]
WITH_EX = {"p_sarimax"}


def forecast(r, p, fit_end, t_idx, ex=None):
    L = list(range(1, p + 1)) if isinstance(p, int) else list(p)
    K = max(L)
    lo = max(K, fit_end - WINDOW)
    Y = r[lo:fit_end]
    if ex is not None:
        em = np.nanmean(ex[lo - 1:fit_end - 1], axis=0)
        ex = np.where(np.isnan(ex), np.nan_to_num(em), ex)
    X = np.column_stack([np.ones(len(Y))] + [r[lo - k:fit_end - k] for k in L]
                        + ([ex[lo - 1:fit_end - 1]] if ex is not None else []))
    ok = ~np.isnan(Y) & ~np.isnan(X).any(axis=1)
    if ok.sum() < 36:
        m = np.nanmean(r[max(0, fit_end - WINDOW):fit_end])
        return np.full(len(t_idx), H * (m if m == m else 0.0))
    b = np.linalg.lstsq(X[ok], Y[ok], rcond=None)[0]
    c, a = b[0], b[1:1 + len(L)]
    if ex is not None:
        c = c + ex[t_idx] @ b[1 + len(L):]
    hist = np.column_stack([r[t_idx - j] for j in range(K)])
    hist = np.where(np.isnan(hist), np.nanmean(Y[ok]), hist)
    tot = np.zeros(len(t_idx))
    for _ in range(H):
        nxt = c + hist[:, [k - 1 for k in L]] @ a
        tot += nxt
        hist = np.column_stack([nxt, hist[:, :-1]]) if K > 1 else nxt[:, None]
    return tot


def main():
    if LIVE:
        rows = pd.read_parquet(MAIN, columns=["date", "RegionID"])
        rows = rows[rows["date"] == rows["date"].max()].reset_index(drop=True).assign(**{Y: np.nan})
    else:
        rows = pd.read_parquet(MAIN, columns=["date", "RegionID", Y])
    months = pd.period_range("1996-01", "2026-12", freq="M")
    mi = {m: i for i, m in enumerate(months)}
    out = []
    for f in PARTS:
        d = pd.read_parquet(f, columns=["RegionID", "date", R1] + (["fips"] + EXOG[:-1] if SEAS else []))
        if SEAS:
            from county_jobs import attach
            d = attach(d)
        d["m"] = d.date.dt.to_period("M").map(mi)
        want = rows[rows.RegionID.isin(d.RegionID.unique())].copy()
        want["m"] = want.date.dt.to_period("M").map(mi)
        wg = dict(tuple(want.groupby("RegionID")))
        for rid, g in d.groupby("RegionID"):
            w = wg.get(rid)
            if w is None:
                continue
            r = np.full(len(months), np.nan)
            r[g.m.to_numpy()] = g[R1].to_numpy()
            ex = None
            if SEAS:
                ex = np.full((len(months), len(EXOG)), np.nan)
                ex[g.m.to_numpy()] = g[EXOG].to_numpy(dtype=float)
            res = {k: np.empty(len(w)) for k in SPECS}
            for yr, wy in w.groupby(w.date.dt.year):
                fit_end = mi[pd.Period(f"{yr}-01", "M")]
                if LIVE:
                    fit_end = int(wy.m.max()) + 1
                pos = w.index.get_indexer(wy.index)
                for k, p in SPECS.items():
                    res[k][pos] = forecast(r, p, fit_end, wy.m.to_numpy(), ex if k in WITH_EX else None)
            out.append(w.drop(columns="m").assign(**res))
        print(f.name, sum(len(o) for o in out), flush=True)
    o = pd.concat(out).sort_values(["date", "RegionID"])
    o.to_parquet(OUT, index=False)
    for c in SPECS:
        print(c, "rmse", round(float(np.sqrt(np.mean((o[Y] - o[c]) ** 2))), 5), "rows", len(o))


if __name__ == "__main__":
    main()
