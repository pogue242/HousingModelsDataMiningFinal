import numpy as np
import pandas as pd

from paths import DATA, raw

OUT = DATA / "jobs_county.parquet"
LAG_MONTHS = 6


def build():
    q = pd.concat([pd.read_csv(f, dtype={"area_fips": str}) for f in sorted(raw("bls_qcew").glob("[0-9][0-9][0-9][0-9]_q[1-4].csv"))])
    q = q[q["agglvl_code"] == 70].copy()
    q["fips"] = q["area_fips"].str.zfill(5)
    q["qp"] = pd.PeriodIndex.from_fields(year=q["year"], quarter=q["qtr"], freq="Q")
    q["emp"] = q[["month1_emplvl", "month2_emplvl", "month3_emplvl"]].mean(axis=1)
    q = q[q["emp"] > 0].sort_values(["fips", "qp"]).set_index(["fips", "qp"])
    emp = np.log(q["emp"].unstack("qp"))
    emp = emp.reindex(columns=pd.period_range(emp.columns.min(), emp.columns.max(), freq="Q"))
    out = (emp - emp.shift(4, axis=1)).stack(future_stack=True).rename("job_emp_yoy").reset_index()
    out.columns = ["fips", "job_q", "job_emp_yoy"]
    out["job_q"] = out["job_q"].astype(str)
    out = out.replace([np.inf, -np.inf], np.nan).dropna().astype({"job_emp_yoy": "float32"})
    DATA.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT, index=False)
    print("county jobs:", out.shape, out["job_q"].min(), "->", out["job_q"].max())


def attach(df):
    d = pd.to_datetime(df["date"])
    m = (d - pd.DateOffset(months=LAG_MONTHS)).dt.to_period("M")
    qp = m.dt.asfreq("Q")
    qp = qp.where(m.dt.month % 3 == 0, qp - 1)
    idx = df.index
    df = df.assign(job_q=qp.astype(str).to_numpy(), _f=df["fips"].astype(str).str.zfill(5).to_numpy())
    c = pd.read_parquet(OUT).rename(columns={"fips": "_f"})
    df = df.merge(c, on=["_f", "job_q"], how="left")
    df.index = idx
    return df.drop(columns=["job_q", "_f"])


if __name__ == "__main__":
    build()
