"""Round 2 protocol (after the 2025-26 hold-out was used): choices are made on a rolling check over 2021-2024.
For each year Y in 2018-2024 a model is trained on clean sales 2003..Y-1 and scores all clean sales of Y (the same
eval sets for every variant). 2021-2024 are scored; 2018-2020 only feed the bias shift, which for year Y uses earlier
years' median out-of-time errors only. The type's settings are in models/<type>/round2.json:
  train_drop: nonmarket() rule dropped from training only (houses: "both"), or null
  shift: "mean3" (full shift by the mean of the last 3 years' errors) or "none"
Every year and the 2021-24 mean are recorded, raw and shifted.
"""
from training import *


def r2_config(kind):
    return json.loads((MODELS / DIRS[kind] / "round2.json").read_text())


def rolling(out, kind, s, feats, variant, members, seeds=(0, 1), years=range(2018, 2025), score_from=2021):
    """Rolling out-of-time check of an equal blend of `members` (final.json-style dicts), averaged over `seeds`."""
    cfg = r2_config(kind)
    drop = nonmarket(s)[cfg["train_drop"]] if cfg.get("train_drop") else None
    err, res = {}, {}
    for y in years:
        tr, ev = split(s, kind, val_year=y)
        if drop is not None:
            tr = tr[~drop.loc[tr.index]]
        t0 = time.time()
        p = np.mean([np.mean([fit_predict(m["model"], tr, ev, feats, m.get("params"), m.get("rounds", 1500), seed,
                                          train_dir="/tmp/catboost_info") for m in members], axis=0) for seed in seeds], axis=0)
        err[y] = float(np.median(p - ev.rel.values))
        res[y] = (ev, p, len(tr), round(time.time() - t0))
        print(variant, y, "median error", round(err[y], 4), f"{res[y][3]}s", flush=True)
    model = "+".join(m["model"] for m in members)
    summ = {"raw": [], "shifted": []}
    for y in [y for y in years if y >= score_from]:
        ev, p, ntr, secs = res[y]
        b = float(np.mean([err[y - k] for k in (1, 2, 3)])) if cfg["shift"] == "mean3" else 0.0
        for name, q in [("raw", p), ("shifted", p - b)]:
            sc = score(ev.rel.values, q)
            summ[name].append(sc)
            record(out, {"variant": variant, "shift": name, "kind": kind, "model": model, "seed": "+".join(map(str, seeds)),
                         "train": f"2003-{y - 1}", "eval": f"{y}-{y}", "n_train": ntr, "n_eval": len(ev),
                         "n_feats": len(feats), **sc, "fit_s": secs, "params": json.dumps({"shift": round(b, 4)})})
    for name, rows in summ.items():
        mean = pd.DataFrame(rows).mean().to_dict()
        record(out, {"variant": variant, "shift": name, "kind": kind, "model": model, "seed": "+".join(map(str, seeds)),
                     "train": "rolling", "eval": f"mean {score_from}-{max(years)}", "n_feats": len(feats), **mean})
    return err
