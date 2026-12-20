import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch import fetch

SEDA = "https://stacks.stanford.edu/file/druid:xh833nn4025"

if __name__ == "__main__":
    for n in ["seda_county_annual_cs_6.0.csv", "seda_county_pool_cs_6.0.csv", "seda_geodist_pool_cs_6.0.csv"]:
        fetch(f"{SEDA}/{n}", HERE / n)
    z = HERE / "GRF25.zip"
    fetch("https://nces.ed.gov/programs/edge/data/GRF25.zip", z)
    if z.exists() and not (HERE / "grf" / "GRF25").exists():
        with zipfile.ZipFile(z) as f:
            f.extractall(HERE / "grf")
        print("  unzipped GRF25.zip -> grf/")
