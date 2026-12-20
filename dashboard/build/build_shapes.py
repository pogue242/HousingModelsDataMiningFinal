import json
import os
import re
import sys
import time
import urllib.request

import numpy as np

import shapefile_lite as SL
import sources as S
from metro_names import cbsa_to_short

OUT = str(S.DATA)
GEO = str(S.GEO / "census")
URL = "https://www2.census.gov/geo/tiger/"
FILES = {"metro": "GENZ2023/shp/cb_2023_us_cbsa_500k.zip",
         "city": "GENZ2023/shp/cb_2023_us_place_500k.zip",
         "zip": "GENZ2020/shp/cb_2020_us_zcta520_500k.zip"}
LODS = {"metro": [0.01, 0.003], "city": [0.01, 0.002], "zip": [0.01, 0.002]}


def fetch(level):
    os.makedirs(GEO, exist_ok=True)
    p = os.path.join(GEO, os.path.basename(FILES[level]))
    if not os.path.exists(p):
        print("downloading", FILES[level])
        urllib.request.urlretrieve(URL + FILES[level], p)
    return p


def norm(s):
    s = str(s).lower().replace("saint ", "st ").replace("sainte ", "ste ").replace("st. ", "st ")
    s = re.sub(r"[^a-z0-9 ]", "", s.replace("-", " "))
    return re.sub(r"\s+", " ", s).strip()


def centroid(rings):
    big = max(rings, key=len)
    return big[:, 0].mean(), big[:, 1].mean()


def match(level, recs, shapes, reg):
    N = len(reg["id"])
    out = np.full(N, -1)
    if level == "zip":
        by = {r["ZCTA5CE20"]: k for k, r in enumerate(recs)}
        for i, z in enumerate(reg["name"]):
            out[i] = by.get(str(z).zfill(5), -1)
    elif level == "metro":
        by_full = {r["NAME"]: k for k, r in enumerate(recs)}
        short = cbsa_to_short([r["NAME"] for r in recs], [n for n in reg["name"] if n])
        by_short = {}
        for k, r in enumerate(recs):
            s = short.get(r["NAME"])
            if s and (s not in by_short or recs[by_short[s]]["ALAND"] < r["ALAND"]):
                by_short[s] = k
        for i in range(N):
            k = by_full.get(reg["full"][i]) if reg["full"][i] else None
            out[i] = k if k is not None else by_short.get(reg["name"][i], -1)
    else:
        by = {}
        for k, r in enumerate(recs):
            if shapes[k]:
                by.setdefault((norm(r["NAME"]), r["STUSPS"]), []).append(k)
        cen = {}
        for i in range(N):
            cands = by.get((norm(reg["name"][i]), reg["state"][i]), [])
            if not cands:
                continue
            lat, lon = reg["lat"][i], reg["lon"][i]
            if lat is None:
                out[i] = max(cands, key=lambda k: recs[k]["ALAND"]) if len(cands) == 1 else -1
                continue
            best, bd = -1, 0.6
            for k in cands:
                if k not in cen:
                    cen[k] = centroid(shapes[k])
                d = np.hypot((cen[k][0] - lon) * np.cos(np.radians(lat)), cen[k][1] - lat)
                if d < bd:
                    best, bd = k, d
            out[i] = best
    seen = {}
    for i in np.argsort([r if r is not None else 1e9 for r in reg["rank"]]):
        k = out[i]
        if k < 0:
            continue
        if k in seen:
            out[i] = -1
        else:
            seen[k] = i
    return out


def encode(shapes, idx, grid):
    feat, ringpt, ringxy, deltas = [0], [0], [], []
    for k in idx:
        nr = 0
        if k >= 0:
            for ring in shapes[k]:
                q = SL.simplify(ring, grid)
                if q is None:
                    continue
                d = np.diff(q, axis=0, prepend=q[:1])
                if np.abs(d).max() > 32767:
                    continue
                ringxy.append(q[0])
                deltas.append(d.astype("<i2"))
                ringpt.append(ringpt[-1] + len(q))
                nr += 1
        feat.append(feat[-1] + nr)
    nR, nP = len(ringxy), ringpt[-1]
    head = np.array([len(idx), nR, nP], "<i4")
    xy = np.array(ringxy, "<i4").reshape(-1) if nR else np.zeros(0, "<i4")
    dd = np.concatenate(deltas).reshape(-1) if nR else np.zeros(0, "<i2")
    return b"".join([head.tobytes(), np.array(feat, "<i4").tobytes(), np.array(ringpt, "<i4").tobytes(),
                     xy.astype("<i4").tobytes(), dd.tobytes()]), nR, nP


def main(levels=("metro", "city", "zip")):
    meta_p = os.path.join(OUT, "meta.json")
    meta = json.load(open(meta_p))
    meta.setdefault("shapes", {})
    for lv in levels:
        t = time.time()
        recs, shapes = SL.read_zip(fetch(lv))
        reg = json.load(open(os.path.join(OUT, f"regions_{lv}.json")))
        idx = match(lv, recs, shapes, reg)
        n = int((idx >= 0).sum())
        lods = []
        for g in LODS[lv]:
            b, nR, nP = encode(shapes, idx, g)
            fn = f"shapes_{lv}_{str(g).replace('.', 'p')}.bin"
            open(os.path.join(OUT, fn), "wb").write(b)
            lods.append({"grid": g, "file": fn, "rings": nR, "points": nP})
            print(f"  {lv} grid {g}: {nR:,} rings, {nP:,} points, {len(b) / 1e6:.1f} MB")
        meta["shapes"][lv] = {"lods": lods, "matched": n, "N": len(idx),
                              "source": os.path.basename(FILES[lv])}
        print(f"{lv}: {n:,} of {len(idx):,} areas matched to a shape ({n / len(idx):.1%}), {time.time() - t:.0f}s")
    json.dump(meta, open(meta_p, "w"), separators=(",", ":"))


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("metro", "city", "zip"))
