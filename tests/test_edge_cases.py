"""Run:  python -m unittest discover -s tests -v   (from the project root)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import clean_data  # noqa: E402
import build_star  # noqa: E402
import generate_sample_data  # noqa: E402
from config import assign_band, TENURE_BANDS, SALARY_BANDS, MIN_GROUP_N  # noqa: E402


class EdgeCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = generate_sample_data.generate(inject_issues=True)
        cls.raw = raw
        cls.df, cls.dq = clean_data.clean(raw)

    def test_missing_tenure_rows_kept_and_flagged(self):
        self.assertEqual(self.dq["missing_tenure"], 15)
        m = self.df[self.df.tenure_missing == 1]
        self.assertTrue((m.tenure_band == "Unknown").all())
        self.assertEqual(len(m), 15)

    def test_unknown_tenure_band_keeps_totals_reconciled(self):
        by_band = self.df.groupby("tenure_band").size().sum()
        self.assertEqual(by_band, len(self.df))

    def test_salary_outliers_flagged_not_deleted(self):
        self.assertGreaterEqual(self.dq["salary_outliers"], 6)       # the 6 injected x8 salaries
        self.assertEqual(len(self.df), self.dq["rows_out"])
        o = self.df[(self.df.is_salary_outlier == 1) & self.df.monthly_income.notna()]
        self.assertTrue((o.monthly_income_capped != o.monthly_income).all())   # capped copy differs, original kept

    def test_invalid_income_nulled_and_band_unknown(self):
        bad = self.df[self.df.monthly_income.isna()]
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad.salary_band.iloc[0], "Unknown")

    def test_single_and_tiny_departments_flagged(self):
        self.assertIn("Legal", self.dq["single_employee_departments"])
        small = self.df[self.df.department.isin(["Legal", "Data Science"])]
        self.assertTrue((small.low_sample_flag == 1).all())
        big = self.df[~self.df.department.isin(["Legal", "Data Science"])]
        self.assertTrue((big.low_sample_flag == 0).all())

    def test_duplicates_and_whitespace(self):
        self.assertEqual(self.dq["exact_duplicates"], 1)
        self.assertNotIn("  Sales ", set(self.df.department))
        self.assertEqual(self.df.employee_number.duplicated().sum(), 0)

    def test_star_schema_keeps_every_row(self):
        tables = build_star.build(self.df)
        self.assertEqual(len(tables["fact_attrition"]), len(self.df))
        self.assertEqual(tables["fact_attrition"].attrition_flag.sum(), self.df.is_attrited.sum())


class BandTests(unittest.TestCase):
    def test_tenure_band_boundaries(self):
        cases = {0: "0-1 yrs", 1: "0-1 yrs", 2: "2-4 yrs", 4: "2-4 yrs", 5: "5-9 yrs", 9: "5-9 yrs",
                 10: "10-19 yrs", 19: "10-19 yrs", 20: "20+ yrs", 40: "20+ yrs", float("nan"): "Unknown"}
        for v, exp in cases.items():
            self.assertEqual(assign_band(v, TENURE_BANDS), exp, v)

    def test_salary_band_boundaries_and_open_top(self):
        self.assertEqual(assign_band(2999, SALARY_BANDS), "Under 3K")
        self.assertEqual(assign_band(3000, SALARY_BANDS), "3K-5.9K")
        self.assertEqual(assign_band(13999, SALARY_BANDS), "9K-13.9K")
        self.assertEqual(assign_band(500000, SALARY_BANDS), "14K+")   # outlier lands in the open top band

    def test_attrition_rate_hand_calculation(self):
        raw = pd.DataFrame({"EmployeeNumber": range(1, 11), "Attrition": ["Yes"] * 3 + ["No"] * 7,
                            "Department": ["Sales"] * 10, "JobRole": ["Rep"] * 10, "Gender": ["Male"] * 10,
                            "MonthlyIncome": [4000] * 10, "YearsAtCompany": [1] * 10, "JobLevel": [1] * 10,
                            "OverTime": ["No"] * 10, "Age": [30] * 10, "MaritalStatus": ["Single"] * 10,
                            "TotalWorkingYears": [5] * 10, "BusinessTravel": ["Non-Travel"] * 10})
        df, dq = clean_data.clean(raw)
        self.assertEqual(dq["overall_attrition_pct"], 30.0)
        self.assertEqual(MIN_GROUP_N, 30)
        self.assertTrue((df.low_sample_flag == 1).all())   # 10 employees < 30


if __name__ == "__main__":
    unittest.main()
