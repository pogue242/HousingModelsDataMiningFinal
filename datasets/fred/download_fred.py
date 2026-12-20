import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch import fetch

SERIES = {
    "MORTGAGE30US": "30-year fixed mortgage rate (weekly)",
    "DGS10": "10-year Treasury yield (daily)",
    "CPIAUCSL": "CPI, all items (monthly)",
    "UNRATE": "unemployment rate (monthly)",
    "WPUIP2311001": "PPI, inputs to residential construction (monthly)",
    "WPU081": "PPI, lumber (monthly)",
    "PERMIT": "new private housing units authorized (monthly, SAAR)",
    "HOUST": "housing starts (monthly, SAAR)",
}

if __name__ == "__main__":
    for s in SERIES:
        fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}", HERE / f"{s}.csv")
