"""Baseline: target choice and data ablation (LightGBM, adding one dataset at a time). Train 2003-2023 (clean), validate on 2024."""
import time
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "best_models" / "code"))  # shared code: base_features.py
import base_features as lib  # noqa: E402
lib.OUT = str(HERE.parents[1] / "best_models" / "data") + "/"  # parquet files from build_dataset.py
from base_features import *  # noqa: E402,F403
OUT = str(HERE) + "/"  # this script's outputs (feat.parquet, results CSV) go next to it
s = add_features(load())
s.to_parquet(OUT + "feat.parquet")
tr = s[(s.date < "2024-01-01") & s.clean]
va = s[(s.date >= "2024-01-01") & (s.date < "2025-01-01")]
print("train", len(tr), "valid", len(va), "valid clean", va.clean.sum(), flush=True)
rows = []
runs = [("BASE (target ln price)", BASE, "y"), ("BASE (target rel)", BASE, "rel"),
        ("+PLUTO", BASE + PLUTO, "rel"), ("+REALTOR", BASE + PLUTO + REALTOR, "rel"),
        ("+COMPS", BASE + PLUTO + REALTOR + COMPS, "rel"), ("+PRIOR = ALL (target rel)", ALL, "rel"),
        ("ALL (target ln price)", ALL, "y")]
for name, cols, target in runs:
    t0 = time.time()
    pred, _ = fit_lgb(tr, cols, target, rounds=800, params={"learning_rate": 0.08})
    p = pred(va) + (va.log_zhvi.values if target == "rel" else 0)
    rows += score(va, p, name, by_kind=name.startswith("+PRIOR"))
    print(f"  {name}: {time.time()-t0:.0f}s", flush=True)
show(rows).to_csv(OUT + "data_ablation.csv", index=False)
