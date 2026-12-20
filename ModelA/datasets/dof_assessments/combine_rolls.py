"""Combine the per-year roll CSVs (roll_fy<YYYY>.csv from build_rolls.py) into:

  roll_fy2009_2019_asmtroll_layout.csv  FY2009-FY2019, the old RPAD layout as is (117 fields + fy, src)
  roll_fy2020_2027_propmast_layout.csv  FY2020-FY2027, the PTS layout as is (139 fields + fy, src)
  roll_fy2009_2027_combined.csv         all years; old fields with the same meaning renamed to the PTS names,
                                        old fields without a match kept with an "asm_" prefix
                                        (blank in FY2020+), PTS-only fields blank in FY2009-FY2019.

The layout files are the per-year files joined byte for byte (one header); the combined file is written with the csv
module (quotes only where needed, like the inputs), one part per year in parallel, then joined.
Then every output is read back from disk and compared value by value with the per-year files. The per-year files
are deleted only if every value matches and the row counts agree. Values stay as text, exactly as in the inputs.
Run from this folder: python3 combine_rolls.py
"""
import csv, glob, os, shutil, sys
from concurrent.futures import ProcessPoolExecutor
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pv

# Old (ASMTROLL) field -> PTS field with the same meaning. Coding differs for a few (noted in the EDA):
# noav 1 vs Y, lot_irreg/bld_ext blank vs R/N, appt_date MM/DD/YYYY vs MM/DD/YY.
# Market and transitional values: old "current" = PTS "prior year" (checked FY2019 vs FY2020: 99.99% / 100% equal).
OLD_TO_NEW = {
    "bble": "parid", "boro": "boro", "block": "block", "lot": "lot", "ease": "ease", "secvol": "secvol",
    "cur_fullval_land": "pymktland", "cur_fullval_tot": "pymkttot", "new_fullval_land": "finmktland", "new_fullval_tot": "finmkttot",
    "curavl": "pytrnland", "curavt": "pytrntot", "curext": "pytrnextot",
    "tent_avl": "tentrnland", "tent_avt": "tentrntot", "tent_ext": "tentrnextot",
    "fin_avl": "fintrnland", "fin_avt": "fintrntot", "fin_ext": "fintrnextot",
    "bldgcl": "bldg_class", "owner": "owner", "housenum_lo": "housenum_lo", "housenum_hi": "housenum_hi",
    "street_name": "street_name", "zip": "zip_code", "total_units": "units", "res_units": "coop_apts",
    "lotfrt": "lot_frt", "lotdep": "lot_dep", "irreg": "lot_irreg", "bldfrt": "bld_frt", "blddep": "bld_dep",
    "ext": "bld_ext", "story": "bld_story", "bldgs": "num_bldgs", "corner": "corner", "land_area": "land_area",
    "gross_sqft": "gross_sqft", "zoning": "zoning", "yrbuilt": "yrbuilt", "yrbuilt_flag": "yrbuilt_flag",
    "yrbuilt_range": "yrbuilt_range", "yralt1": "yralt1", "yralt1_range": "yralt1_range", "yralt2": "yralt2",
    "yralt2_range": "yralt2_range", "cp_boro": "cpb_boro", "cp_dist": "cpb_dist", "noav": "noav",
    "condo_numbr": "condo_number", "condo_sfx1": "condo_sfx1", "condo_sfx2": "condo_sfx2", "condo_sfx3": "condo_sfx3",
    "aptno": "aptno", "ap_boro": "appt_boro", "ap_block": "appt_block", "ap_lot": "appt_lot", "ap_ease": "appt_ease",
    "ap_date": "appt_date", "protest": "protest_1", "protest2": "protest_2", "old_protest": "protest_old",
    "attorney_group": "attorney_group1", "attorney_group2": "attorney_group2", "old_attorney_group": "attorney_group_old",
    "reuc": "reuc_ref", "geosupport_rc": "geosupport_rc", "coop_num": "coop_num", "fy": "fy", "src": "src",
}
OUT_OLD = "roll_fy2009_2019_asmtroll_layout.csv"
OUT_NEW = "roll_fy2020_2027_propmast_layout.csv"
OUT_ALL = "roll_fy2009_2027_combined.csv"
BLOCK = 1 << 26


def header(path):
    with open(path, newline="") as f:
        return next(csv.reader(f))


def join_files(paths, out):
    """Concatenate CSVs that share a header, keeping the first header only."""
    with open(out, "wb") as w:
        for i, p in enumerate(paths):
            with open(p, "rb") as r:
                first = r.readline()
                if i == 0:
                    w.write(first)
                shutil.copyfileobj(r, w, 1 << 24)


def combined_part(f, all_cols, is_old):
    """One year's rows in the combined column order (no header), written to f + '.part'."""
    cols = header(f)
    name = {c: OLD_TO_NEW.get(c, "asm_" + c) for c in cols} if is_old else {c: c for c in cols}
    pos = {name[c]: i for i, c in enumerate(cols)}
    idx = [pos.get(c, -1) for c in all_cols]
    n = 0
    with open(f, newline="") as r, open(f + ".part", "w", newline="") as w:
        rd, wr = csv.reader(r), csv.writer(w)
        next(rd)
        for row in rd:
            wr.writerow([row[i] if i >= 0 else "" for i in idx])
            n += 1
    return f"wrote {f}: {n:,} rows"


def read(path):
    cols = header(path)
    return pv.read_csv(path, read_options=pv.ReadOptions(block_size=BLOCK),
                       convert_options=pv.ConvertOptions(column_types={c: pa.string() for c in cols},
                                                         strings_can_be_null=False))


class Stream:
    """Read a big CSV back in order, n rows at a time."""
    def __init__(self, path):
        cols = header(path)
        self.r = pv.open_csv(path, read_options=pv.ReadOptions(block_size=BLOCK),
                             convert_options=pv.ConvertOptions(column_types={c: pa.string() for c in cols},
                                                               strings_can_be_null=False))
        self.buf = None

    def take(self, n):
        parts, have = [], 0
        while have < n:
            if self.buf is None or len(self.buf) == 0:
                try:
                    self.buf = pa.Table.from_batches([self.r.read_next_batch()])
                except StopIteration:
                    break
            k = min(n - have, len(self.buf))
            parts.append(self.buf.slice(0, k))
            self.buf = self.buf.slice(k)
            have += k
        return pa.concat_tables(parts) if parts else None

    def done(self):
        return (self.buf is None or len(self.buf) == 0) and self.take(1) is None


def same(a, b):
    return len(a) == len(b) and pc.all(pc.equal(a, b)).as_py() in (True, None)


def main():
    files = sorted(glob.glob("roll_fy[0-9][0-9][0-9][0-9].csv"))
    old = [f for f in files if int(f[7:11]) <= 2019]
    new = [f for f in files if int(f[7:11]) >= 2020]
    old_cols, new_cols = header(old[0]), header(new[0])
    assert all(header(f) == old_cols for f in old) and all(header(f) == new_cols for f in new), "headers differ within a layout"
    assert set(OLD_TO_NEW) <= set(old_cols) and set(OLD_TO_NEW.values()) <= set(new_cols)
    unmatched = [c for c in old_cols if c not in OLD_TO_NEW]
    all_cols = new_cols[:-2] + ["asm_" + c for c in unmatched] + ["fy", "src"]
    print(f"{len(old)} old-layout files, {len(new)} new-layout files; combined: {len(all_cols)} columns "
          f"({len(OLD_TO_NEW) - 2} merged, {len(unmatched)} old-only as asm_*, {len(new_cols) - len(OLD_TO_NEW)} new-only)", flush=True)

    join_files(old, OUT_OLD)
    join_files(new, OUT_NEW)
    print(f"wrote {OUT_OLD} and {OUT_NEW}", flush=True)
    with ProcessPoolExecutor(6) as ex:
        for msg in ex.map(combined_part, files, [all_cols] * len(files), [f in old for f in files]):
            print(msg, flush=True)
    with open(OUT_ALL, "w", newline="") as w:
        csv.writer(w).writerow(all_cols)
    with open(OUT_ALL, "ab") as w:
        for f in files:
            with open(f + ".part", "rb") as r:
                shutil.copyfileobj(r, w, 1 << 24)
            os.remove(f + ".part")
    print(f"wrote {OUT_ALL}", flush=True)

    # Read every output back and compare value by value with the per-year files.
    ok = True
    s_old, s_new, s_all = Stream(OUT_OLD), Stream(OUT_NEW), Stream(OUT_ALL)
    for f in files:
        t = read(f)
        is_old = f in old
        part = (s_old if is_old else s_new).take(len(t))
        whole = s_all.take(len(t))
        bad = [c for c in t.column_names if not same(t[c], part[c])]
        name = (lambda c: OLD_TO_NEW.get(c, "asm_" + c)) if is_old else (lambda c: c)
        bad_all = [c for c in t.column_names if not same(t[c], whole[name(c)])]
        filled = {name(c) for c in t.column_names}
        not_blank = [c for c in all_cols if c not in filled and pc.any(pc.not_equal(whole[c], "")).as_py()]
        status = "ok" if not (bad or bad_all or not_blank) else f"MISMATCH layout:{bad} combined:{bad_all} extra:{not_blank}"
        print(f"check {f}: {len(t):,} rows {status}", flush=True)
        ok = ok and status == "ok"
    for s, p in ((s_old, OUT_OLD), (s_new, OUT_NEW), (s_all, OUT_ALL)):
        if not s.done():
            print(f"MISMATCH {p} has extra rows")
            ok = False
    if not ok:
        print("checks failed: per-year files kept")
        sys.exit(1)
    for f in files:
        os.remove(f)
    print(f"all values match; deleted {len(files)} per-year files")


if __name__ == "__main__":
    main()
