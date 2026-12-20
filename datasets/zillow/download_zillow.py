import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch import fetch

BASE = "https://files.zillowstatic.com/research/public_csvs"


def files():
    out = {}
    for geo in ["Zip", "City", "County", "Metro", "State"]:
        for ptype in ["sfrcondo", "sfr", "condo"]:
            name = f"{geo}_zhvi_uc_{ptype}_tier_0.33_0.67_sm_sa_month.csv"
            out[name] = f"{BASE}/zhvi/{name}"
        if geo != "State":
            name = f"{geo}_zori_uc_sfrcondomfr_sm_month.csv"
            out[name] = f"{BASE}/zori/{name}"
        if geo != "City":
            name = f"{geo}_zhvi_uc_sfrcondo_tier_0.33_0.67_month.csv"
            out[name] = f"{BASE}/zhvi/{name}"
    return out


if __name__ == "__main__":
    for name, url in files().items():
        fetch(url, HERE / name)
