"""Convert the DOF final assessment roll zips in raw/ (from fetch_rolls.py) into one CSV per fiscal year.

Writes roll_fy<YYYY>.csv: every tax lot, every field, values kept as text with padding stripped,
plus fy (fiscal year) and src (raw file name). One row per lot per fiscal year.
Inputs per year: tax class 1 + tax classes 2-4 + utility (REUC) text files. Skipped: the combined
all-class "ORE" files (avroll1234, tc1234, and tc234_22.zip, which holds the FY2022 ORE file), the FY2027
supplemental roll (different layout), and a stray fy27_tc1.zip nested inside the FY2009 tc1.zip.
Two layouts:
  FY2009-FY2019 ASMTROLL (117 fields, no header): names from raw/tarfieldcodes.pdf, in file order.
  FY2020+ PROPMAST (139 fields, header in some files): names from raw/layout-pts-property-master.xlsx.
Run from this folder: python3 build_rolls.py, then python3 combine_rolls.py (which merges these per-year files
into the layout and combined CSVs and deletes them once every value checks out).
"""
import csv, io, re, sys, zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAW = Path("raw")

ASMTROLL = """bble boro block lot ease secvol district year4
cur_fullval_land cur_fullval_tot new_fullval_land new_fullval_tot fullval_chgdt
curavl curavt curexl curext curavl_act curavt_act curexl_act curext_act
tent_chgdt tent_avl tent_avt tent_exl tent_ext tent_avl_act tent_avt_act tent_exl_act tent_ext_act
fin_chgdt fin_avl fin_avt fin_exl fin_ext fin_avl_act fin_avt_act fin_exl_act fin_ext_act
tax_class old_tax_class cbn_tax_class bldgcl exmtcl owner housenum_lo housenum_hi street_name zip total_units res_units
lotfrt lotdep lot_acre irreg bldfrt blddep bld_var ext story bldgs corner land_area gross_sqft zoning
yrbuilt yrbuilt_flag yrbuilt_range yralt1 yralt1_range yralt2 yralt2_range cp_boro cp_dist
limitation old_limitation status1 status2 newlot droplot delchg corchg nodesc noav valref mbldg
condo_numbr condo_sfx1 condo_sfx2 condo_sfx3 condo_421a comint_land comint_bldg aptno
ap_boro ap_block ap_lot ap_ease ap_date ap_time
protest attorney_group applicant protest2 attorney_group2 applicant2 old_protest old_attorney_group old_applicant
reuc geosupport_rc coop_num exempt_indicator ex_count ex_chgdt dchgdt summary_chgdt""".split()

PROPMAST = """parid boro block lot ease subident_reuc rectype taxyr ident subident roll_section secvol
pymktland pymkttot pyactland pyacttot pyactextot pytrnland pytrntot pytrnextot pytxbtot pytxbextot pytaxclass
tenmktland tenmkttot tenactland tenacttot tenactextot tentrnland tentrntot tentrnextot tentxbtot tentxbextot tentaxclass
cbnmktland cbnmkttot cbnactland cbnacttot cbnactextot cbntrnland cbntrntot cbntrnextot cbntxbtot cbntxbextot cbntaxclass
finmktland finmkttot finactland finacttot finactextot fintrnland fintrntot fintrnextot fintxbtot fintxbextot fintaxclass
curmktland curmkttot curactland curacttot curactextot curtrnland curtrntot curtrnextot curtxbtot curtxbextot curtaxclass
period newdrop noav valref bldg_class owner zoning housenum_lo housenum_hi street_name zip_code geosupport_rc stcode
lot_frt lot_dep lot_irreg bld_frt bld_dep bld_ext bld_story corner land_area num_bldgs
yrbuilt yrbuilt_range yrbuilt_flag yralt1 yralt1_range yralt2 yralt2_range coop_apts units reuc_ref aptno coop_num
cpb_boro cpb_dist appt_date appt_boro appt_block appt_lot appt_ease condo_number condo_sfx1 condo_sfx2 condo_sfx3
uaf_land uaf_bldg protest_1 protest_2 protest_old attorney_group1 attorney_group2 attorney_group_old
gross_sqft hotel_area_gross office_area_gross residential_area_gross retail_area_gross loft_area_gross
factory_area_gross warehouse_area_gross storage_area_gross garage_area other_area_gross reuc_description
extractdt pytaxflag tentaxflag cbntaxflag fintaxflag curtaxflag""".split()
assert len(ASMTROLL) == 117 and len(PROPMAST) == 139


def fiscal_year(name):
    """tc1.zip -> 2009, tc1_10.zip -> 2010, final_tc1_2023.zip -> 2023, fy24_tc1.zip -> 2024."""
    nums = re.findall(r"\d+", name.replace("tc1234", "").replace("tc234", "").replace("tc24", "")
                      .replace("tc1", "").replace("tc2", "").replace("1234", ""))
    if not nums:
        return 2009
    n = int(nums[-1])
    return n if n > 1000 else 2000 + n


def inputs():
    """Zips per fiscal year, skipping the combined all-class files."""
    years = defaultdict(list)
    for z in sorted(RAW.glob("*.zip")):
        if any(s in z.name for s in ("avroll1234", "tc1234", "supplemental")):
            continue
        years[fiscal_year(z.name)].append(z)
    return dict(sorted(years.items()))


def build(fy, zips):
    names, n, report = None, 0, []
    out = Path(f"roll_fy{fy}.csv")
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        for z in zips:
            with zipfile.ZipFile(z) as zf:
                members = [m for m in zf.namelist() if not m.startswith("__MACOSX")
                           and m.lower().endswith(".txt") and "_ORE_" not in m.upper()]
                for m in members:
                    k = 0
                    with io.TextIOWrapper(zf.open(m), encoding="latin-1", newline="") as t:
                        for line in t:
                            r = line.rstrip("\r\n").split("\t")
                            if r[0].strip().upper() in ("PARID", "BBLE"):  # header row
                                continue
                            if len(r) in (118, 140) and r[-1].strip() == "":  # trailing tab
                                r = r[:-1]
                            layout = {117: ASMTROLL, 139: PROPMAST}.get(len(r))
                            if layout is None:
                                raise ValueError(f"{z.name}/{m}: {len(r)} fields on data line {k + 1}")
                            if names is None:
                                names = layout
                                w.writerow(names + ["fy", "src"])
                            elif layout is not names:
                                raise ValueError(f"{z.name}/{m}: layout changes inside FY{fy}")
                            w.writerow([v.strip() for v in r] + [fy, z.name])
                            k += 1
                    report.append(f"  {z.name}/{m}: {k:,} rows")
                    n += k
    return f"FY{fy}: {n:,} rows, {len(names)} fields -> {out}\n" + "\n".join(report)


def main():
    years = inputs()
    for fy, zips in years.items():
        print(fy, [z.name for z in zips])
    with ProcessPoolExecutor(4) as ex:
        for msg in ex.map(build, years.keys(), years.values()):
            print(msg, flush=True)
    print("DONE")


if __name__ == "__main__":
    sys.exit(main())
