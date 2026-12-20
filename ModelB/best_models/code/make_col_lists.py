import json

import pyarrow.parquet as pq

from paths import CONFIG, PANELS

MON = PANELS
OUTDIR = CONFIG / "columns_61_by_dataset"
BASE = json.loads((CONFIG / "columns_61.json").read_text())["columns"]
OWN = ("all_", "us_all_", "met_all_", "cty_all_", "rel_all_")
EXTRA = {"zip_all": ("acs_", "hh_", "sch_"), "county": (), "metro": ()}


def schema(level):
    p = MON / f"panel_{level}"
    return set(pq.read_schema(sorted(p.glob("part_*.parquet"))[0] if p.is_dir() else p.with_suffix(".parquet")).names)


for level in ("zip_all", "metro", "county"):
    have = schema(level)
    for series in ("all", "sfr", "condo", "rent"):
        out = []
        for c in BASE:
            if c.startswith(OWN):
                c = c.replace("all_", f"{series}_", 1) if c.startswith("all_") else c.replace("_all_", f"_{series}_", 1)
            if c in have or c.startswith(EXTRA[level]):
                out.append(c)
        out = list(dict.fromkeys(out))
        OUTDIR.mkdir(parents=True, exist_ok=True)
        f = OUTDIR / f"{level}_{series}.json"
        f.write_text(json.dumps({"description": f"the 61-column list carried to {level}, {series} (make_col_lists.py); "
                                                "State, size rank and month are always added by the trainer",
                                 "n_columns": len(out), "columns": out}, indent=1) + "\n")
        print(f"{f.name}: {len(out)} columns")
