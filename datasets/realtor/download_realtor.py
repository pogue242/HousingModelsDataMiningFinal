import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch import fetch

BASE = "https://econdata.s3-us-west-2.amazonaws.com/Reports/Core"

if __name__ == "__main__":
    for g in ["Zip", "County", "Metro"]:
        name = f"RDC_Inventory_Core_Metrics_{g}_History.csv"
        fetch(f"{BASE}/{name}", HERE / name)
