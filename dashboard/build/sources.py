import os
import subprocess
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent
SITE = BUILD.parent
MAIN = SITE.parent
MODEL_A = Path(os.environ.get("MODEL_A") or MAIN / "ModelA").resolve()
MODEL_B = Path(os.environ.get("MODEL_B") or MAIN / "ModelB").resolve()
OUT = Path(os.environ.get("DASHBOARD_OUT") or SITE).resolve()
DATA, PRES = OUT / "data", OUT / "pres_data"
GEO = SITE / "extra_data"

MONTHLY = MODEL_B / "best_models/output/monthly"
LIVE = MODEL_B / "best_models/output/live"
TABLES = MODEL_B / "best_models/data"
PANELS = TABLES / "monthly"
CODE = [MODEL_B / "best_models/code"]
TEST_START = "2014-01-01"
FOLDER = {"bps": "census_permits_population", "census_pop": "census_permits_population"}
if not MONTHLY.exists():
    sys.exit(f"Model B not found at {MODEL_B} (set MODEL_B to its folder)")
sys.path.insert(0, str(CODE[0]))


def raw(source):
    return MODEL_B / "datasets" / FOLDER.get(source, source)


def zillow(level, stem):
    return raw("zillow") / f"{level.capitalize()}_{stem}.csv"


def join_parts():
    subprocess.run([sys.executable, "split_large_files.py", "join"], check=True, cwd=CODE[0])


def build_panels():
    if (PANELS / "panel_metro.parquet").exists() and (PANELS / "panel_county.parquet").exists() \
            and any((PANELS / "panel_zip_all").glob("part_*.parquet")) and (TABLES / "schools_county.parquet").exists():
        return
    for step in (["build_panel_monthly.py", "metro", "county", "zip_all"], ["school_features.py"]):
        print("running Model B", " ".join(step), flush=True)
        subprocess.run([sys.executable] + step, check=True, cwd=CODE[0])


def describe():
    return f"Model B at {MODEL_B}; Model A at {MODEL_A}; writing to {OUT}"
