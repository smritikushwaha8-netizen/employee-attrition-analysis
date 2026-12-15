"""Build star-schema CSVs (for Power BI CSV mode and for testing) plus the Oracle staging file.

Outputs in data/processed/star/: dim_department, dim_job_role, dim_demographics, dim_tenure_band,
dim_salary_band, fact_attrition, and stg_employee.csv (exact input for sql/02_load_staging.ctl).
"""
import pandas as pd
from config import (CLEAN_FILE, STAR_DIR, STG_COLUMNS, TENURE_BANDS, SALARY_BANDS, UNKNOWN)


def band_dim(bands, key, lo_name, hi_name):
    rows = [(0, UNKNOWN, None, None, 99)]
    rows += [(i + 1, lbl, lo, hi, so) for i, (lbl, lo, hi, so) in enumerate(bands)]
    return pd.DataFrame(rows, columns=[key, "band_label", lo_name, hi_name, "sort_order"])


def build(df):
    dep = pd.DataFrame({"department_name": sorted(df["department"].unique())})
    dep.insert(0, "department_key", range(1, len(dep) + 1))

    role = df[["department", "job_role"]].drop_duplicates().sort_values(["department", "job_role"])
    role.columns = ["department_name", "job_role_name"]
    role.insert(0, "job_role_key", range(1, len(role) + 1))

    demo = (df[["gender", "marital_status", "age_band"]].drop_duplicates()
            .sort_values(["gender", "marital_status", "age_band"]).reset_index(drop=True))
    demo.insert(0, "demographic_key", range(1, len(demo) + 1))

    ten = band_dim(TENURE_BANDS, "tenure_band_key", "min_years", "max_years_exclusive")
    sal = band_dim(SALARY_BANDS, "salary_band_key", "min_income", "max_income_exclusive")

    f = (df.merge(dep, left_on="department", right_on="department_name")
           .merge(role, left_on=["department", "job_role"], right_on=["department_name", "job_role_name"],
                  suffixes=("", "_r"))
           .merge(demo, on=["gender", "marital_status", "age_band"])
           .merge(ten[["tenure_band_key", "band_label"]], left_on="tenure_band", right_on="band_label")
           .drop(columns="band_label")
           .merge(sal[["salary_band_key", "band_label"]], left_on="salary_band", right_on="band_label"))
    fact = f[["employee_number", "department_key", "job_role_key", "demographic_key", "tenure_band_key",
              "salary_band_key", "attrition_flag", "age", "monthly_income", "monthly_income_capped",
              "years_at_company", "years_since_last_promotion", "total_working_years", "job_level",
              "job_satisfaction", "work_life_balance", "performance_rating", "over_time", "business_travel",
              "is_salary_outlier", "tenure_missing", "low_sample_flag"]]
    assert len(fact) == len(df), "Fact row count must equal cleaned row count (a dimension join dropped rows)"
    return {"dim_department": dep, "dim_job_role": role, "dim_demographics": demo,
            "dim_tenure_band": ten, "dim_salary_band": sal, "fact_attrition": fact.sort_values("employee_number")}


def main(clean_path=CLEAN_FILE, out_dir=STAR_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(clean_path, keep_default_na=False, na_values=[""])
    tables = build(df)
    for name, t in tables.items():
        t.to_csv(out_dir / f"{name}.csv", index=False)
    df[STG_COLUMNS].to_csv(out_dir / "stg_employee.csv", index=False)
    print("Star schema written:", ", ".join(f"{k}({len(v)})" for k, v in tables.items()))
    return tables


if __name__ == "__main__":
    main()
