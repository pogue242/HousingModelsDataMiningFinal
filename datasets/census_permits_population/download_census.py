import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch import fetch

POP = "https://www2.census.gov/programs-surveys/popest/datasets"
POP_FILES = {
    "co-est00int-tot.csv": f"{POP}/2000-2010/intercensal/county/co-est00int-tot.csv",
    "co-est2020-alldata.csv": f"{POP}/2010-2020/counties/totals/co-est2020-alldata.csv",
    "co-est2025-alldata.csv": f"{POP}/2020-2025/counties/totals/co-est2025-alldata.csv",
}

if __name__ == "__main__":
    for y in range(2000, 2026):
        fetch(f"https://www2.census.gov/econ/bps/County/co{y}a.txt", HERE / f"co{y}a.txt")
    for name, url in POP_FILES.items():
        fetch(url, HERE / name)
