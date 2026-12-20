from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "datasets"
DATA = ROOT / "best_models" / "data"
PANELS = DATA / "monthly"
OUTPUT = ROOT / "best_models" / "output"
MONTHLY = OUTPUT / "monthly"
LIVE = OUTPUT / "live"
CONFIG = ROOT / "best_models" / "config"

_FOLDER = {"bps": "census_permits_population", "census_pop": "census_permits_population"}


def raw(source: str) -> Path:
    return DATASETS / _FOLDER.get(source, source)
