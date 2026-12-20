import time
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (housing-research student project)"


def fetch(url: str, dest: Path, retries: int = 3) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  skip  {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
            print(f"  ok    {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")
            return
        except Exception as e:
            print(f"  fail  {dest.name} attempt {attempt}: {e}")
            time.sleep(2 * attempt)
    if tmp.exists():
        tmp.unlink()


def read_key(name: str) -> str:
    import os
    k = os.environ.get(name)
    env = Path(__file__).resolve().parents[1] / ".env"
    if not k and env.exists():
        for line in env.read_text().splitlines():
            if line.startswith(name + "="):
                k = line.split("=", 1)[1].strip()
    if not k:
        raise SystemExit(f"{name} not found: set it in the environment or in a .env file at the repo root")
    return k
