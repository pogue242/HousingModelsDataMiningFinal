"""Round-2 final for one type: equal LightGBM + CatBoost + XGBoost blend (final.json settings), `seeds` seeds per member
(round2.json), the round-2 training cleaning and bias shift, trained on clean sales 2003..END and scored on every clean
sale after END (to 2026-10). No leakage: training rows are all dated <= END, and the shift only uses blends trained to
Y-1 and scored on Y for Y = END-2..END (one seed each; data a model built at the end of END would have). Features of
test rows use sales at least 2 months older, as in every run (nowcast: comps and the ZHVI known at sale time).
Saves the fitted models so predict() can reuse them.
Forecast mode (5th argument "forecast"): every test-row feature is frozen at Dec END (training.type_data cutoff mode: comps,
prior sale, roll value and unit features only see sales up to Dec END), and the zip index is frozen at the value a
Dec END sale would use (Oct END). Predicted price = predicted rel + that frozen index, so the error includes the market
moves after END. The shift fits (years <= END) are the same as in nowcast mode. Leak check: forecast_check.py.
Usage (from best_models/code/): python train_model.py sfr|condo|coop END OUT [nowcast|forecast] [round2.json|round1.json]
"""
from rolling_validation import *

MEMBER_FILES = {"lgb": "txt", "cb": "cbm", "xgb": "json"}


def split_end(s, kind, end, start=2003):
    k = s[(s.kind == kind) & s.clean]
    yr = k.date.dt.year
    tr, te = k[(yr >= start) & (yr <= end)], k[yr > end]
    assert tr.date.max() < te.date.min()
    return tr, te


def frozen_log_zhvi(df, end):
    """log ZHVI each row would get if it sold in Dec END (index month Oct END), with build_dataset.py's fallbacks."""
    zp = pd.read_parquet(lib.OUT + "zhvi.parquet")
    z = zp[zp.m == pd.Period(f"{end}-10", "M")]
    j = df[["zip", "kind"]].merge(z, on="zip", how="left")
    v = np.where(j.kind == "sfr", j.sfr.fillna(j.sfrcondo), j.condo.fillna(j.sfrcondo))
    v = pd.Series(np.log(v), index=df.index)
    return v.fillna(v.groupby(df.borough).transform("median"))


def predict(model_dir, df):
    """Predicted ln(price) for rows of training.type_data(kind) (after the run's feature module) from a saved run."""
    import lightgbm as lgb, xgboost as xgb
    from catboost import CatBoostRegressor
    d = Path(model_dir)
    meta = json.loads((d / "meta.json").read_text())
    feats, cats = meta["features"], json.loads((d / "xgb_cats.json").read_text())
    cat_cols = [c for c in feats if c in CATS]
    member_preds = []
    for m in meta["members"]:
        ps = []
        for seed in meta["seeds"]:
            f = str(d / f"{m}_s{seed}.{MEMBER_FILES[m]}")
            if m == "lgb":
                ps.append(lgb.Booster(model_file=f).predict(to_lgb(df, feats, cats)))
            elif m == "cb":
                ps.append(CatBoostRegressor().load_model(f).predict(df[feats].assign(**{c: df[c].fillna("NA").astype(str) for c in cat_cols})))
            else:
                ps.append(xgb.Booster(model_file=f).predict(xgb.DMatrix(to_lgb(df, feats, cats), enable_categorical=True)))
        member_preds.append(np.mean(ps, axis=0))
    return (df.y - df.rel).values + np.mean(member_preds, axis=0) - meta["shift"]


if __name__ == "__main__":
    kind, end, out = sys.argv[1], int(sys.argv[2]), MODELS / sys.argv[3]
    mode = sys.argv[4] if len(sys.argv) > 4 else "nowcast"
    assert mode in ("nowcast", "forecast")
    out.mkdir(parents=True, exist_ok=True)
    # optional 6th argument: settings file in models/<type>/ (default round2.json; round1.json = the round-1 final's rules)
    r2_file = sys.argv[5] if len(sys.argv) > 5 else "round2.json"
    cfg, r2 = json.loads((MODELS / DIRS[kind] / "final.json").read_text()), json.loads((MODELS / DIRS[kind] / r2_file).read_text())
    members, seeds = cfg["members"], list(range(r2["seeds"]))
    s, spec = type_data(kind, cutoff_mi=end * 12 + 11 if mode == "forecast" else None)
    feats = spec["features"]
    drop = nonmarket(s)[r2["train_drop"]] if r2.get("train_drop") else None
    clean_tr = lambda tr: tr if drop is None else tr[~drop.loc[tr.index]]
    fit = lambda m, tr, ev, seed, keep=None: fit_predict(m["model"], tr, ev, feats, m.get("params"), m.get("rounds", 1500),
                                                         seed, train_dir="/tmp/catboost_info", keep=keep)
    base = {"kind": kind, "n_feats": len(feats), "model": "lgb+cb+xgb", "mode": mode}

    # bias shift from blends trained to Y-1 and scored on Y: mean3 = mean over Y = end-2..end; half1 = half of Y = end
    errs = []
    if r2["shift"] in ("mean3", "half1"):
        for y in range(end - 2 if r2["shift"] == "mean3" else end, end + 1):
            tr, ev = split(s, kind, val_year=y)
            tr = clean_tr(tr)
            assert tr.date.max().year <= y - 1 <= end
            p = np.mean([fit(m, tr, ev, 0) for m in members], axis=0)
            errs.append(float(np.median(p - ev.rel.values)))
            record(out, {**base, "variant": f"shift fit: trained 2003-{y - 1}, scored {y}", "seed": 0, "train": f"2003-{y - 1}",
                         "eval": f"{y}-{y}", "n_train": len(tr), "n_eval": len(ev), **score(ev.rel.values, p)})
    shift = float(np.mean(errs)) * (0.5 if r2["shift"] == "half1" else 1.0) if errs else 0.0

    tr, te = split_end(s, kind, end)
    tr = clean_tr(tr)
    if mode == "forecast":  # index known at the end of END; rel is then measured against it
        fz = frozen_log_zhvi(te, end)
        te = te.assign(log_zhvi=fz, rel=te.y - fz)
    y = te.rel.values
    yrs = lambda d: f"{d.date.dt.year.min()}-{d.date.dt.year.max()}"
    preds, saved, cats = {}, [], None
    for m in members:
        t0, ps = time.time(), []
        for seed in seeds:
            keep = []
            ps.append(fit(m, tr, te, seed, keep))
            obj = keep[0]
            if m["model"] == "xgb":
                obj, cats = obj
            f = out / f"{m['model']}_s{seed}.{MEMBER_FILES[m['model']]}"
            obj.save_model(str(f))
            saved.append(f.name)
        preds[m["model"]] = np.mean(ps, axis=0)
        record(out, {**base, "variant": f"member {m['model']} ({len(seeds)} seeds)", "model": m["model"], "seed": "+".join(map(str, seeds)),
                     "train": yrs(tr), "eval": yrs(te), "n_train": len(tr), "n_eval": len(te), **score(y, preds[m["model"]]),
                     "fit_s": round(time.time() - t0)})
    raw = np.mean(list(preds.values()), axis=0)
    blend = raw - shift
    for name, p in [("blend, no shift", raw), ("final blend", blend)]:
        record(out, {**base, "variant": name, "seed": "+".join(map(str, seeds)), "train": yrs(tr), "eval": yrs(te),
                     "n_train": len(tr), "n_eval": len(te), **score(y, p), "params": json.dumps({"shift": shift, "errs": errs})})
    if cats is None:  # no xgb member: category lists for lgb come from the training set
        cats = {c: sorted(tr[c].fillna("NA").astype(str).unique()) for c in feats if c in CATS}
    (out / "xgb_cats.json").write_text(json.dumps(cats))
    (out / "meta.json").write_text(json.dumps({
        "kind": kind, "features": feats, "members": [m["model"] for m in members], "member_settings": members, "seeds": seeds,
        "shift": shift, "shift_rule": r2["shift"], "shift_errors": errs, "train": yrs(tr), "train_drop": r2.get("train_drop"),
        "test": yrs(te), "mode": mode, "feature_module": spec.get("feature_module"), "fix_values": spec.get("fix_values"), "files": saved}, indent=1))
    for f in ["features.json", "final.json", r2_file]:
        shutil_src = MODELS / DIRS[kind] / f
        (out / f).write_text(shutil_src.read_text())
    pd.DataFrame({"idx": te.index, "year": te.date.dt.year.values, "rel": y, "blend": blend, **preds}).to_parquet(out / "preds_test.parquet")

    e = pd.DataFrame({"e": blend - y, "year": te.date.dt.year.values, "boro": te.borough.values,
                      "decile": pd.qcut(te.y, 10, labels=False).values + 1, "prior_sale": te.prev_rel.notna().values,
                      "realtor": te.realtor_match.values})
    parts = []
    for by in ["year", "boro", "decile", "prior_sale", "realtor"]:
        g = e.groupby(by).e
        parts.append(pd.DataFrame({"by": by, "rows": g.size(), "MdAPE": g.apply(lambda x: np.median(np.abs(np.exp(x) - 1))),
                                   "within10": g.apply(lambda x: (np.abs(np.exp(x) - 1) < .1).mean()),
                                   "bias": g.apply(lambda x: np.exp(np.median(x)) - 1)}).reset_index().rename(columns={by: "group"}))
    pd.concat(parts).to_csv(out / "errors.csv", index=False)

    chk = predict(out, te) - (te.y - te.rel).values
    print("reload check, max abs diff:", float(np.abs(chk - blend).max()), flush=True)
    print("done", flush=True)
