from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import StandardScaler

from feature_groups import GROUPS, keep_to_drop
from paths import DATA, LIVE, MONTHLY, PANELS


class QuantileClipper(BaseEstimator, TransformerMixin):

    def fit(self, X, y=None):
        X = np.asarray(X, dtype="float64")
        self.lo_ = np.nanpercentile(X, 1, axis=0)
        self.hi_ = np.nanpercentile(X, 99, axis=0)
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype="float64"), self.lo_, self.hi_)

PROC = DATA
REP = MONTHLY

ID_COLS = {"date", "RegionID", "RegionName", "fips", "metro_name", "metro_cbsa", "level", "SizeRank"}

LGB_PARAMS = dict(objective="regression", learning_rate=0.03, num_leaves=63,
                  min_child_samples=200, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.7, reg_lambda=1.0, n_estimators=600,
                  n_jobs=12, verbose=-1)


def feature_columns(df: pd.DataFrame, drop_groups: list[str]) -> list[str]:
    feats = []
    for c in df.columns:
        if c in ID_COLS or c.startswith("y_"):
            continue
        if c.endswith("_logp"):
            continue
        if any(c.startswith(g) for g in drop_groups):
            continue
        feats.append(c)
    return feats


def xs_r2(y, p, dates):
    d = pd.DataFrame({"y": y, "p": p, "d": dates})
    yd = d["y"] - d.groupby("d")["y"].transform("mean")
    pd_ = d["p"] - d.groupby("d")["p"].transform("mean")
    return float(1 - np.sum((yd - pd_) ** 2) / np.sum(yd ** 2))


def metrics(y, p, mom, dates=None):
    err = y - p
    big = np.abs(y) > 0.02
    return {
        "n": int(len(y)),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "mae": float(np.mean(np.abs(err))),
        "r2_vs_zero": float(1 - np.sum(err ** 2) / np.sum(y ** 2)),
        "r2_vs_momentum": float(1 - np.sum(err ** 2) / np.sum((y - mom) ** 2)),
        "dir_acc": float(np.mean(np.sign(p) == np.sign(y))),
        "dir_acc_big": float(np.mean(np.sign(p[big]) == np.sign(y[big]))) if big.any() else np.nan,
        "r2_xs": xs_r2(y, p, dates) if dates is not None else np.nan,
    }


def add_extras(df: pd.DataFrame, level: str, extras: list[str]) -> pd.DataFrame:
    base = level.split("_")[0]
    if "schools" in extras:
        if base in ("zip", "city", "county"):
            sc = pd.read_parquet(PROC / "schools_county.parquet")
            df["sch_year"] = df["date"].dt.year - 1
            df = df.merge(sc, on=["fips", "sch_year"], how="left").drop(columns="sch_year")
        if base == "zip":
            sz = pd.read_parquet(PROC / "schools_zip.parquet")
            df = df.merge(sz.rename(columns={"zip": "RegionName"}), on="RegionName", how="left")
            early = pd.to_datetime(df["date"]) < "2020-01-01"
            df.loc[early, [c for c in sz.columns if c.startswith("sch_dist_")]] = np.nan
    if ("acs" in extras or "hh" in extras) and base in ("zip", "county"):
        kind, keycol = ("zcta", "RegionName") if base == "zip" else ("county", "fips")
        d = pd.to_datetime(df["date"])
        df["_v"] = np.where(d.dt.month == 12, d.dt.year - 1, d.dt.year - 2)
        df["_k"] = df[keycol].astype(str).str.zfill(5)
        if "acs" in extras:
            a = _census("acs", kind)
            df = df.merge(a.rename(columns={"key": "_k", "vintage": "_v"}), on=["_k", "_v"], how="left")
            df["acs_gap_value"] = (df["all_logp"] - df["acs_log_income"]).astype("float32")
            df["acs_gap_rent"] = (np.log(12) + df["rent_logp"] - df["acs_log_income"]).astype("float32")
        if "hh" in extras:
            h = _census("hh", kind)
            df = df.merge(h.rename(columns={"key": "_k", "vintage": "_v"}), on=["_k", "_v"], how="left")
        df = df.drop(columns=["_k", "_v"])
    return df


_CENSUS = {}


def _census(which, kind):
    if (which, kind) not in _CENSUS:
        if which == "acs":
            from add_acs_features import load
            t = load(kind)
        else:
            from add_household_features import features
            t = features(kind)
        num = [c for c in t.columns if c not in ("key", "vintage")]
        t[num] = t[num].replace([np.inf, -np.inf], np.nan).astype("float32")
        _CENSUS[(which, kind)] = t
    return _CENSUS[(which, kind)]


def split_parts(parts, idx, cats, level, extras, ycol, mom_col, cutoff, t0, t1, train_sample, max_train, rng,
                live=False):
    n_tr = ((idx["date"] < cutoff) & ((idx["date"].dt.month % 3 == 0) | (train_sample != "quarter"))).sum()
    rate = min(1.0, max_train / n_tr) if max_train else 1.0
    trs, tes = [], []
    for f in parts:
        d = pd.read_parquet(f)
        d = d[d[mom_col].notna()]
        te = d[(d["date"] >= t0) & (d["date"] < t1)]
        d = d[d[ycol].notna()]
        tr = d[d["date"] < cutoff]
        if train_sample == "quarter":
            tr = tr[tr["date"].dt.month % 3 == 0]
        if rate < 1:
            tr = tr[rng.random(len(tr)) < rate]
        if not live:
            te = te[te[ycol].notna()]
        del d
        for x, out in ((tr, trs), (te, tes)):
            x = add_extras(x.copy(), level, list(extras))
            num = x.select_dtypes("number").columns
            x[num] = x[num].replace([np.inf, -np.inf], np.nan)
            x["State"] = pd.Categorical(x["State"].astype(str), categories=cats)
            out.append(x)
    tr, te = pd.concat(trs, ignore_index=True), pd.concat(tes, ignore_index=True)
    return tr.sort_values(["date", "RegionID"], ignore_index=True), te.sort_values(["date", "RegionID"], ignore_index=True)


ALWAYS = ("State", "log_size_rank", "month")


def run(level, target, test_years, max_train, drop_groups, tag, seed=0, extras=(),
        train_sample="all", ridge_max=0, cols=None, no_split=False, live=False, pending=False):
    series, hz = target.rsplit("_", 1)
    h = int(hz.rstrip("m"))
    ycol = f"y_{target}"
    mom_col = f"{series}_r{h}"
    parts = sorted((PANELS / f"panel_{level}").glob("part_*.parquet"))
    if parts:
        idx = pd.concat([pd.read_parquet(f, columns=["date", ycol, mom_col, "State"]) for f in parts])
        origin = idx.loc[idx[mom_col].notna(), "date"].max()
        idx = idx[idx[ycol].notna() & idx[mom_col].notna()]
        cats = sorted(idx["State"].astype(str).unique())
        n_rows = len(idx)
        df = pq.ParquetFile(parts[0]).read_row_group(0).to_pandas().head(2000)
        df = add_extras(df, level, list(extras))
        feats = feature_columns(df, drop_groups)
    else:
        df = pd.read_parquet(PANELS / f"panel_{level}.parquet")
        origin = df.loc[df[mom_col].notna(), "date"].max()
        keep_new = (df["date"] == origin) if live else (
            (df["date"] > origin - pd.offsets.MonthEnd(h)) & (df["date"] < origin) if pending else False)
        df = df[df[ycol].notna() | keep_new].reset_index(drop=True)
        df = add_extras(df, level, list(extras))
        num = df.select_dtypes("number").columns
        df[num] = df[num].replace([np.inf, -np.inf], np.nan)
        feats = feature_columns(df, drop_groups)
        n_rows = len(df)
    if cols is not None:
        missing = sorted(set(cols) - set(feats))
        assert not missing, f"--cols names columns the panel does not have: {missing}"
        feats = [c for c in feats if c in cols or c in ALWAYS]
    num_feats = [c for c in feats if c != "State"]
    ar_cols =[f"{series}_r1", f"{series}_r3", f"{series}_r12"]
    print(f"[{level} {target} {tag}] rows {n_rows:,}  features {len(feats)}" + (f"  ({len(parts)} parts)" if parts else ""))

    rng = np.random.default_rng(seed)
    records, preds_all, imp = [], [], None
    if live:
        test_years = [origin.year]
        print(f"  live: train on every row with a known outcome, forecast from {origin.date()}")
    first_pend = origin - pd.offsets.MonthEnd(h - 1)
    if pending:
        test_years = sorted({first_pend.year, (origin - pd.offsets.MonthEnd(1)).year})
        print(f"  pending: forecasts from {first_pend.date()} to {(origin - pd.offsets.MonthEnd(1)).date()}")
    pend_out = []
    for Y in test_years:
        test_start = pd.Timestamp(f"{Y}-01-01")
        cutoff = test_start - pd.DateOffset(months=h)
        test_end = pd.Timestamp(f"{Y + 1}-01-01")
        if live:
            test_start, cutoff, test_end = origin, origin + pd.Timedelta(days=1), origin + pd.Timedelta(days=1)
        if pending:
            test_start, test_end = max(test_start, first_pend - pd.Timedelta(days=1)), min(test_end, origin)
        if parts:
            tr, te = split_parts(parts, idx, cats, level, extras, ycol, mom_col, cutoff, test_start,
                                 test_end, train_sample, max_train, rng, live=live or pending)
        else:
            tr = df[(df["date"] < cutoff) & df[ycol].notna()]
            te = df[(df["date"] >= test_start) & (df["date"] < test_end)]
        tr = tr[tr[mom_col].notna()]
        if train_sample == "quarter":
            tr = tr[tr["date"].dt.month % 3 == 0]
        te = te[te[mom_col].notna()]
        if len(tr) < 500 or len(te) < 50:
            continue
        if max_train and len(tr) > max_train:
            tr = tr.iloc[rng.choice(len(tr), max_train, replace=False)]
        y_tr, y_te = tr[ycol].to_numpy(), te[ycol].to_numpy()
        mom = te[mom_col].to_numpy() * (h / int(mom_col.rsplit("r", 1)[1]))
        P = {"zero": np.zeros(len(te)), "mean": np.full(len(te), y_tr.mean()), "momentum": mom}

        ok = tr[ar_cols].notna().all(axis=1)
        if ok.sum() < 500:
            continue
        ar =LinearRegression().fit(tr.loc[ok, ar_cols], y_tr[ok.to_numpy()])
        P["ar"] = ar.predict(te[ar_cols].fillna(0))

        nf = [c for c in num_feats if tr[c].notna().any()]
        ridge = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                              QuantileClipper(), StandardScaler(), Ridge(alpha=10.0))
        if ridge_max and len(tr) > ridge_max:
            ri = rng.choice(len(tr), ridge_max, replace=False)
            ridge.fit(tr[nf].iloc[ri], y_tr[ri])
        else:
            ridge.fit(tr[nf], y_tr)
        P["ridge"] = ridge.predict(te[nf])

        t0 = time.time()
        gbm = lgb.LGBMRegressor(**LGB_PARAMS, random_state=seed)
        gbm.fit(tr[feats], y_tr, categorical_feature=["State"] if "State" in feats else "auto")
        P["lgbm"] = gbm.predict(te[feats])
        imp = pd.Series(gbm.booster_.feature_importance("gain"), index=feats)

        rel_feats = feats
        y_rel = y_tr - tr.groupby("date")[ycol].transform("mean").to_numpy()
        gbm_rel = lgb.LGBMRegressor(**LGB_PARAMS, random_state=seed)
        gbm_rel.fit(tr[rel_feats], y_rel, categorical_feature=["State"] if "State" in rel_feats else "auto")
        rel = gbm_rel.predict(te[rel_feats])
        rel = rel - pd.Series(rel).groupby(te["date"].to_numpy()).transform("mean").to_numpy()
        nat = pd.Series(P["ar"]).groupby(te["date"].to_numpy()).transform("mean").to_numpy()
        P["ar+lgbm_rel"] = nat + rel

        def dev(p):
            return p - pd.Series(p).groupby(te["date"].to_numpy()).transform("mean").to_numpy()
        P["ar+ridge_xs"] = nat + dev(P["ridge"])
        P["ar+ens_xs"] = nat + (rel + dev(P["lgbm"]) + dev(P["ridge"])) / 3
        if no_split:
            P["ridge+lgbm"] = (P["ridge"] + P["lgbm"]) / 2

        out = te[["date", "RegionID", "RegionName", ycol]].copy()
        for name, p in P.items():
            out[f"p_{name}"] = p
        if live:
            out["train_last_date"] = tr["date"].max()
            LIVE.mkdir(parents=True, exist_ok=True)
            fn = LIVE / f"live_{level}_{tag or target}.parquet"
            out.to_parquet(fn, index=False)
            print(f"  live: train {len(tr):,} rows to {tr['date'].max().date()}, {len(te):,} forecasts -> {fn.name}  "
                  f"({time.time() - t0:.0f}s)")
            print("  mean forecast by model: " + ", ".join(f"{k} {np.mean(v):+.4f}" for k, v in P.items()))
            return None
        if pending:
            out["train_last_date"] = tr["date"].max()
            pend_out.append(out)
            print(f"  pending {Y}: train {len(tr):,} rows to {tr['date'].max().date()}, {len(te):,} forecasts on "
                  f"{te['date'].nunique()} months ({time.time() - t0:.0f}s)")
            continue
        for name, p in P.items():
            records.append({"year": Y, "model": name, **metrics(y_te, p, mom, te["date"].to_numpy())})
        preds_all.append(out)
        r = {k: v for k, v in records[-1].items() if k in ("rmse", "dir_acc")}
        print(f"  {Y}: train {len(tr):>9,} test {len(te):>7,}  lgbm {r}  ({time.time() - t0:.0f}s)")

    if pending:
        LIVE.mkdir(parents=True, exist_ok=True)
        fn = LIVE / f"pending_{level}_{tag or target}.parquet"
        out = pd.concat(pend_out, ignore_index=True)
        out.to_parquet(fn, index=False)
        print(f"  pending: {len(out):,} forecasts -> {fn.name}")
        print(out.groupby("date")["p_ar+ens_xs"].mean().round(4).to_string())
        return None
    res = pd.DataFrame(records)
    preds = pd.concat(preds_all)
    pooled = []
    for name in res["model"].unique():
        y = preds[ycol].to_numpy()
        mom = preds["p_momentum"].to_numpy()
        pooled.append({"model": name, **metrics(y, preds[f"p_{name}"].to_numpy(), mom, preds["date"].to_numpy())})
    pooled = pd.DataFrame(pooled).sort_values("rmse")
    REP.mkdir(parents=True, exist_ok=True)
    stem = f"{level}_{target}{'_' + tag if tag else ''}"
    res.to_csv(REP / f"wf_{stem}_by_year.csv", index=False)
    pooled.to_csv(REP / f"wf_{stem}_pooled.csv", index=False)
    preds.to_parquet(REP / f"preds_{stem}.parquet", index=False)
    if imp is not None:
        imp.sort_values(ascending=False).to_csv(REP / f"importance_{stem}.csv", header=["gain"])
    print(pooled.round(4).to_string(index=False))
    return pooled


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", default="metro")
    ap.add_argument("--target", default="all_12m")
    ap.add_argument("--years", default="2010-2025")
    ap.add_argument("--max-train", type=int, default=0)
    ap.add_argument("--drop", default="", help="comma list of feature prefixes to ablate")
    ap.add_argument("--tag", default="")
    ap.add_argument("--extra", default="", help="comma list of optional feature groups, e.g. schools")
    ap.add_argument("--train-sample", choices=["quarter", "all"], default="all",
                    help="train on quarter-end rows only, or on every month")
    ap.add_argument("--ridge-max", type=int, default=0,
                    help="fit ridge on at most this many random training rows (memory)")
    ap.add_argument("--keep", default="",
                    help=f"comma list of feature groups to keep (all others dropped): {','.join(GROUPS)}")
    ap.add_argument("--cols", default="",
                    help="JSON list (best_models/config/*.json) or text file with one column per line: train on exactly "
                         "these columns (+ State, size rank, month)")
    ap.add_argument("--no-split", action="store_true",
                    help="also save the no-split model: average of ridge and LightGBM on the whole change (p_ridge+lgbm)")
    ap.add_argument("--pending", action="store_true",
                    help="forecasts from the months between the last tested one and the latest month, walk-forward "
                         "rule of their year (best_models/output/live/pending_<level>_<tag>.parquet)")
    ap.add_argument("--live", action="store_true",
                    help="live forecast: fit once on every known outcome, forecast from the latest month "
                         "(best_models/output/live/live_<level>_<tag>.parquet; nothing in output/monthly is written)")
    a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-"))
    cols = None
    if a.cols.endswith(".json"):
        cols = json.loads(Path(a.cols).read_text())["columns"]
    elif a.cols:
        cols = [c.strip() for c in Path(a.cols).read_text().splitlines() if c.strip() and not c.startswith("#")]
    drop = [d for d in a.drop.split(",") if d]
    if a.keep:
        drop += keep_to_drop([k for k in a.keep.split(",") if k])
    extras = [e for e in a.extra.split(",") if e]
    run(a.level, a.target, list(range(y0, y1 + 1)), a.max_train, drop, a.tag, extras=extras,
        train_sample=a.train_sample, ridge_max=a.ridge_max, cols=cols, no_split=a.no_split,
        live=a.live, pending=a.pending)


if __name__ == "__main__":
    main()
