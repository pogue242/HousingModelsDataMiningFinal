import io
import struct
import zipfile

import numpy as np


def _dbf(b):
    n, hlen, rlen = struct.unpack("<IHH", b[4:12])
    fields, off = [], 32
    while b[off] != 0x0D:
        name = b[off:off + 11].split(b"\0")[0].decode("latin-1")
        fields.append((name, b[off + 11:off + 12].decode(), b[off + 16]))
        off += 32
    recs, pos = [], hlen
    for _ in range(n):
        row, p = {}, pos + 1
        for name, typ, ln in fields:
            v = b[p:p + ln].decode("latin-1").strip()
            if typ in "NF" and v:
                try:
                    v = float(v) if "." in v else int(v)
                except ValueError:
                    pass
            row[name] = v
            p += ln
        recs.append(row)
        pos += rlen
    return recs


def _shp(b):
    shapes, pos, end = [], 100, len(b)
    while pos + 8 <= end:
        clen = struct.unpack(">i", b[pos + 4:pos + 8])[0] * 2
        c = pos + 8
        st = struct.unpack("<i", b[c:c + 4])[0]
        rings = []
        if st in (5, 15, 25):
            nparts, npts = struct.unpack("<ii", b[c + 36:c + 44])
            parts = np.frombuffer(b, "<i4", nparts, c + 44)
            pts = np.frombuffer(b, "<f8", 2 * npts, c + 44 + 4 * nparts).reshape(-1, 2)
            bounds = list(parts) + [npts]
            rings = [pts[bounds[k]:bounds[k + 1]] for k in range(nparts)]
        shapes.append(rings)
        pos = c + clen
    return shapes


def read_zip(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()
    shp = next(n for n in names if n.endswith(".shp"))
    dbf = next(n for n in names if n.endswith(".dbf"))
    return _dbf(z.read(dbf)), _shp(z.read(shp))


def _dp(q, tol):
    n = len(q)
    if n < 3:
        return q
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        p, d = q[a], q[b] - q[a]
        seg = q[a + 1:b] - p
        L = np.hypot(*d)
        dist = np.abs(d[0] * seg[:, 1] - d[1] * seg[:, 0]) / L if L > 0 else np.hypot(seg[:, 0], seg[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tol:
            m = a + 1 + k
            keep[m] = True
            stack += [(a, m), (m, b)]
    return q[keep]


def simplify(ring, grid, tol=1.0):
    q = np.round(ring / grid).astype(np.int64)
    if len(q) and (q[0] == q[-1]).all():
        q = q[:-1]
    if len(q) < 3:
        return None
    keep = np.any(q != np.roll(q, 1, axis=0), axis=1)
    q = q[keep]
    if len(q) < 3:
        return None
    far = int(np.argmax(np.hypot(*(q - q[0]).T)))
    a = _dp(np.vstack([q[:far + 1]]), tol)
    b = _dp(np.vstack([q[far:], q[:1]]), tol)
    q = np.vstack([a[:-1], b[:-1]])
    if len(q) < 3:
        return None
    x, y = q[:, 0].astype(float), q[:, 1].astype(float)
    if abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) < 2:
        return None
    return q
