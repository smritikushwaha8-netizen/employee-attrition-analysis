"""Clean the IBM HR attrition data, handle the three required edge cases, and write a data-quality report.

Edge-case policy (also documented in docs/problem_statement_kpis.md):
  1. Missing tenure   -> row KEPT, tenure_missing=1, tenure_band='Unknown' (so totals still reconcile).
  2. Salary outliers  -> Tukey fences (1.5*IQR) within job level; row KEPT and flagged is_salary_outlier=1.
                         A capped copy (monthly_income_capped) is used only for averages.
  3. Tiny departments -> groups with n < MIN_GROUP_N get low_sample_flag=1; rates are shown but marked unreliable.
Usage: python python/clean_data.py [--raw PATH] [--out-dir DIR] [--report PATH]
"""
import argparse
import re
import numpy as np
import pandas as pd
from config import (RAW_FILE, SAMPLE_FILE, PROC_DIR, CLEAN_FILE, DOCS_DIR, MIN_GROUP_N, UNKNOWN,
                    TENURE_BANDS, SALARY_BANDS, AGE_BANDS, assign_band)

NUMERIC = ["age", "daily_rate", "distance_from_home", "education", "employee_number", "environment_satisfaction",
           "hourly_rate", "job_involvement", "job_level", "job_satisfaction", "monthly_income", "monthly_rate",
           "num_companies_worked", "percent_salary_hike", "performance_rating", "relationship_satisfaction",
           "stock_option_level", "total_working_years", "training_times_last_year", "work_life_balance",
           "years_at_company", "years_in_current_role", "years_since_last_promotion", "years_with_curr_manager"]
CATEGORICAL = ["department", "job_role", "gender", "marital_status", "business_travel", "over_time",
               "education_field"]
REQUIRED = ["employee_number", "attrition", "department", "job_role", "gender", "monthly_income",
            "years_at_company", "job_level", "over_time"]


def snake(col):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", col.strip()).lower()


def tukey_fences(s, k=1.5):
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    return q1 - k * iqr, q3 + k * iqr


def clean(raw):
    """Return (clean_df, dq) where dq is a dict of data-quality counts."""
    dq = {"rows_in": len(raw)}
    df = raw.copy()
    df.columns = [snake(c) for c in df.columns]
    missing_cols = [c for c in REQUIRED if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Input is missing required columns: {missing_cols}")

    # 1. text hygiene
    for c in df.select_dtypes(include=["object", "string"]).columns:
        df[c] = df[c].astype("string").str.strip().replace("", pd.NA)

    # 2. duplicates
    dq["exact_duplicates"] = int(df.duplicated().sum())
    df = df.drop_duplicates()
    dq["duplicate_employee_ids"] = int(df["employee_number"].duplicated().sum())
    df = df.drop_duplicates(subset="employee_number", keep="first")

    # 3. constant (zero-information) columns
    const = [c for c in df.columns if df[c].nunique(dropna=False) <= 1 and c not in REQUIRED]  # never drop a required column
    dq["constant_columns_dropped"] = const
    df = df.drop(columns=const)

    # 4. types
    dq["non_numeric_coerced"] = {}
    for c in [c for c in NUMERIC if c in df.columns]:
        before = df[c].isna().sum()
        df[c] = pd.to_numeric(df[c], errors="coerce")
        bad = int(df[c].isna().sum() - before)
        if bad:
            dq["non_numeric_coerced"][c] = bad

    # 5. target variable
    att = df["attrition"].astype("string").str.strip().str.title()
    valid = att.isin(["Yes", "No"])
    dq["invalid_attrition_rows_dropped"] = int((~valid).sum())
    df = df[valid].copy()
    df["attrition"] = att[valid]
    df["is_attrited"] = (df["attrition"] == "Yes").astype(int)

    # 6. invalid values -> NaN (kept, flagged downstream)
    dq["invalid_income_set_null"] = int((df["monthly_income"] <= 0).sum())
    df.loc[df["monthly_income"] <= 0, "monthly_income"] = np.nan
    dq["negative_tenure_set_null"] = int((df["years_at_company"] < 0).sum())
    df.loc[df["years_at_company"] < 0, "years_at_company"] = np.nan
    if "age" in df.columns:
        dq["age_out_of_range_flagged"] = int(((df["age"] < 18) | (df["age"] > 70)).sum())
    if "total_working_years" in df.columns:
        dq["tenure_gt_total_experience"] = int((df["years_at_company"] > df["total_working_years"]).sum())

    # 7. categorical gaps
    dq["categorical_filled_unknown"] = {}
    for c in [c for c in CATEGORICAL if c in df.columns]:
        n = int(df[c].isna().sum())
        if n:
            dq["categorical_filled_unknown"][c] = n
        df[c] = df[c].fillna(UNKNOWN)

    # EDGE CASE 1: missing tenure
    df["tenure_missing"] = df["years_at_company"].isna().astype(int)
    dq["missing_tenure"] = int(df["tenure_missing"].sum())
    df["tenure_band"] = df["years_at_company"].map(lambda v: assign_band(v, TENURE_BANDS))

    # EDGE CASE 2: salary outliers (Tukey fences within job level; global fences for tiny levels)
    g_lo, g_hi = tukey_fences(df["monthly_income"].dropna())
    lo = pd.Series(g_lo, index=df.index)
    hi = pd.Series(g_hi, index=df.index)
    for _, idx in df.groupby("job_level", dropna=True).groups.items():
        inc = df.loc[idx, "monthly_income"].dropna()
        if len(inc) >= 8:
            lo.loc[idx], hi.loc[idx] = tukey_fences(inc)
    df["is_salary_outlier"] = ((df["monthly_income"] < lo) | (df["monthly_income"] > hi)).astype(int)
    df["monthly_income_capped"] = df["monthly_income"].clip(lower=lo, upper=hi)
    dq["salary_outliers"] = int(df["is_salary_outlier"].sum())
    dq["salary_outlier_attrition_rate"] = (float(df.loc[df.is_salary_outlier == 1, "is_attrited"].mean() * 100)
                                           if dq["salary_outliers"] else None)
    df["salary_band"] = df["monthly_income"].map(lambda v: assign_band(v, SALARY_BANDS))
    if "age" in df.columns:
        df["age_band"] = df["age"].map(lambda v: assign_band(v, AGE_BANDS))
    else:
        df["age_band"] = UNKNOWN

    # EDGE CASE 3: tiny departments / groups
    df["dept_headcount"] = df.groupby("department")["employee_number"].transform("size")
    df["low_sample_flag"] = (df["dept_headcount"] < MIN_GROUP_N).astype(int)
    sizes = df.groupby("department").size()
    dq["small_departments"] = {k: int(v) for k, v in sizes[sizes < MIN_GROUP_N].items()}
    dq["single_employee_departments"] = [k for k, v in sizes.items() if v == 1]

    df = df.rename(columns={"attrition": "attrition_label"})
    df["attrition_flag"] = df["is_attrited"]
    dq["rows_out"] = len(df)
    dq["leavers"] = int(df["is_attrited"].sum())
    dq["overall_attrition_pct"] = round(df["is_attrited"].mean() * 100, 2)
    dq["missing_by_column"] = {c: int(n) for c, n in df.isna().sum().items() if n}
    return df.reset_index(drop=True), dq


def write_report(dq, path, source_label, raw_path):
    rows_removed = dq["rows_in"] - dq["rows_out"]
    banner = ("> **WARNING: this report was generated from SYNTHETIC demo data, not the real IBM file.** "
              "Re-run with the real CSV for real results.\n\n") if source_label == "SYNTHETIC" else ""
    ok = lambda n: "OK" if not n else "ACTION TAKEN"
    L = [f"# Data-Quality Report\n\n{banner}Source file: `{raw_path}`  |  Data source: **{source_label}**\n",
         "## 1. Row reconciliation\n",
         "| Step | Rows |\n|---|---|",
         f"| Rows read | {dq['rows_in']} |",
         f"| Exact duplicate rows removed | {dq['exact_duplicates']} |",
         f"| Duplicate EmployeeNumber removed (kept first) | {dq['duplicate_employee_ids']} |",
         f"| Rows with invalid Attrition value removed | {dq['invalid_attrition_rows_dropped']} |",
         f"| **Rows after cleaning** | **{dq['rows_out']}** (removed {rows_removed}) |",
         f"| Leavers (Attrition = Yes) | {dq['leavers']} |",
         f"| Overall attrition rate | {dq['overall_attrition_pct']}% |\n",
         "## 2. Required edge cases\n",
         "| Edge case | Found | Status | Handling |\n|---|---|---|---|",
         f"| Missing tenure (YearsAtCompany) | {dq['missing_tenure']} | {ok(dq['missing_tenure'])} | "
         "Row kept; `tenure_missing=1`; band = `Unknown` (shown as its own bar, never silently dropped) |",
         f"| Salary outliers (1.5xIQR within job level) | {dq['salary_outliers']} | {ok(dq['salary_outliers'])} | "
         "Row kept; `is_salary_outlier=1`; capped copy used only for averages; salary BANDS are unaffected "
         "because the top band is open-ended |",
         f"| Departments with fewer than {MIN_GROUP_N} employees | {len(dq['small_departments'])} | "
         f"{ok(dq['small_departments'])} | `low_sample_flag=1`; dashboards label the rate "
         "'LOW SAMPLE' and the Power BI measure `Attrition Rate (reliable)` returns blank |",
         f"| Single-employee departments | {len(dq['single_employee_departments'])} | "
         f"{ok(dq['single_employee_departments'])} | Same rule: a 1-person group can only show 0% or 100% |\n"]
    if dq["small_departments"]:
        L.append("Small departments found: " + ", ".join(f"{k} (n={v})" for k, v in dq["small_departments"].items()) + "\n")
    if dq["salary_outlier_attrition_rate"] is not None:
        L.append(f"Attrition rate among salary outliers: {dq['salary_outlier_attrition_rate']:.1f}%\n")
    L += ["## 3. Other checks\n", "| Check | Result |\n|---|---|",
          f"| Invalid income (<= 0) set to null | {dq['invalid_income_set_null']} |",
          f"| Negative tenure set to null | {dq['negative_tenure_set_null']} |",
          f"| Age outside 18-70 (flagged only) | {dq.get('age_out_of_range_flagged', 'n/a')} |",
          f"| Tenure greater than total working years (flagged only) | {dq.get('tenure_gt_total_experience', 'n/a')} |",
          f"| Non-numeric values coerced to null | {dq['non_numeric_coerced'] or 'none'} |",
          f"| Categorical blanks filled with 'Unknown' | {dq['categorical_filled_unknown'] or 'none'} |",
          f"| Constant columns dropped | {', '.join(dq['constant_columns_dropped']) or 'none'} |\n",
          "## 4. Remaining nulls by column\n"]
    L.append("None." if not dq["missing_by_column"] else
             "| Column | Nulls |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in dq["missing_by_column"].items()))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(raw_path=None, out_dir=None, report_path=None, source_label=None):
    raw_path = raw_path or (RAW_FILE if RAW_FILE.exists() else SAMPLE_FILE)
    source_label = source_label or ("REAL (IBM)" if raw_path == RAW_FILE else "SYNTHETIC")
    out_dir = out_dir or PROC_DIR
    report_path = report_path or DOCS_DIR / "data_quality_report.md"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(raw_path)
    df, dq = clean(raw)
    df.to_csv(out_dir / "employee_clean.csv", index=False)
    write_report(dq, report_path, source_label, str(raw_path.name if hasattr(raw_path, "name") else raw_path))
    print(f"Cleaned {dq['rows_in']} -> {dq['rows_out']} rows | attrition {dq['overall_attrition_pct']}% "
          f"| missing tenure {dq['missing_tenure']} | salary outliers {dq['salary_outliers']}")
    return df, dq


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw")
    ap.add_argument("--out-dir")
    ap.add_argument("--report")
    a = ap.parse_args()
    from pathlib import Path
    main(Path(a.raw) if a.raw else None, Path(a.out_dir) if a.out_dir else None,
         Path(a.report) if a.report else None)
