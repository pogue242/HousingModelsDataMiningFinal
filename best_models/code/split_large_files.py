import math
import re
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 95e6
TARGET = 85e6
PART = re.compile(r"^(?P<stem>.+)\.part(?P<n>\d\d)\.(?P<ext>csv|parquet)$")
SEARCH = ["datasets", "best_models/output"]


def split_csv(f):
    with open(f, "rb") as h:
        header = h.readline()
        n = math.ceil(f.stat().st_size / TARGET)
        size = math.ceil((f.stat().st_size - len(header)) / n)
        k = 0
        while True:
            chunk = h.read(size)
            if not chunk:
                break
            chunk += h.readline()
            k += 1
            (f.parent / f"{f.stem}.part{k:02d}.csv").write_bytes(header + chunk)
    return k


def split_parquet(f):
    t = pq.read_table(f)
    n = math.ceil(f.stat().st_size / TARGET)
    rows = math.ceil(t.num_rows / n)
    for k in range(n):
        pq.write_table(t.slice(k * rows, rows), f.parent / f"{f.stem}.part{k + 1:02d}.parquet", compression="zstd")
    return n


def split():
    big = [f for d in SEARCH for f in (ROOT / d).rglob("*") if f.is_file() and f.suffix in (".csv", ".parquet")
           and f.stat().st_size > LIMIT and not PART.match(f.name)]
    for f in sorted(big):
        n = split_csv(f) if f.suffix == ".csv" else split_parquet(f)
        print(f"{f.relative_to(ROOT)}: {f.stat().st_size / 1e6:.0f} MB -> {n} parts")
        f.unlink()
    write_gitignore()


def groups():
    g = {}
    for d in SEARCH:
        for p in (ROOT / d).rglob("*.part*.*"):
            m = PART.match(p.name)
            if m:
                g.setdefault(p.parent / f"{m['stem']}.{m['ext']}", []).append(p)
    return {k: sorted(v) for k, v in sorted(g.items())}


def join():
    for out, parts in groups().items():
        if out.exists():
            continue
        if out.suffix == ".csv":
            with open(out, "wb") as h:
                for i, p in enumerate(parts):
                    b = p.read_bytes()
                    h.write(b if i == 0 else b[b.index(b"\n") + 1:])
        else:
            pq.write_table(pa.concat_tables([pq.read_table(p) for p in parts]), out, compression="zstd")
        print(f"joined {out.relative_to(ROOT)} from {len(parts)} parts")


def write_gitignore():
    gi = ROOT / ".gitignore"
    lines = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    head = "# rebuilt by best_models/code/split_large_files.py join (too big for GitHub; the .partNN files are committed)"
    keep = lines[:lines.index(head)] if head in lines else lines
    gi.write_text("\n".join(keep + [head] + ["/" + str(o.relative_to(ROOT)).replace("\\", "/") for o in groups()]) + "\n",
                  encoding="utf-8")


if __name__ == "__main__":
    {"split": split, "join": join}[sys.argv[1] if len(sys.argv) > 1 else "join"]()
