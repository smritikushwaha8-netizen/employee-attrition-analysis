"""Shared paths and business rules. Band definitions here MUST match sql/03_transform_load.sql."""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
RAW_FILE = RAW_DIR / "WA_Fn-UseC_-HR-Employee-Attrition.csv"      # real IBM dataset (download from Kaggle)
SAMPLE_FILE = RAW_DIR / "sample_synthetic_hr_attrition.csv"       # synthetic fallback, same schema
PROC_DIR = ROOT / "data" / "processed"
STAR_DIR = PROC_DIR / "star"
CLEAN_FILE = PROC_DIR / "employee_clean.csv"
META_FILE = PROC_DIR / "run_metadata.json"
CHART_DIR = ROOT / "outputs" / "charts"
DOCS_DIR = ROOT / "docs"
SQL_DIR = ROOT / "sql"

MIN_GROUP_N = 30          # groups smaller than this are flagged "LOW SAMPLE" (single-employee depts etc.)
UNKNOWN = "Unknown"

# (label, lower bound inclusive, upper bound exclusive or None, sort order)
TENURE_BANDS = [("0-1 yrs", 0, 2, 1), ("2-4 yrs", 2, 5, 2), ("5-9 yrs", 5, 10, 3),
                ("10-19 yrs", 10, 20, 4), ("20+ yrs", 20, None, 5)]
SALARY_BANDS = [("Under 3K", 0, 3000, 1), ("3K-5.9K", 3000, 6000, 2), ("6K-8.9K", 6000, 9000, 3),
                ("9K-13.9K", 9000, 14000, 4), ("14K+", 14000, None, 5)]
AGE_BANDS = [("18-25", 18, 26, 1), ("26-35", 26, 36, 2), ("36-45", 36, 46, 3),
             ("46-55", 46, 56, 4), ("56+", 56, None, 5)]

# Columns written to the Oracle staging table / stg_employee.csv (order matters for the .ctl file)
STG_COLUMNS = ["employee_number", "age", "gender", "marital_status", "department", "job_role", "job_level",
               "business_travel", "over_time", "monthly_income", "years_at_company",
               "years_since_last_promotion", "total_working_years", "job_satisfaction", "work_life_balance",
               "performance_rating", "attrition_flag", "age_band", "tenure_band", "salary_band",
               "is_salary_outlier", "tenure_missing"]


def assign_band(value, bands):
    """Return the band label for a numeric value (half-open intervals), or UNKNOWN."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return UNKNOWN
    for label, lo, hi, _ in bands:
        if value >= lo and (hi is None or value < hi):
            return label
    return UNKNOWN
