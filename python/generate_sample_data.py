"""Generate a SYNTHETIC dataset with the same schema as the IBM HR Attrition dataset.

Only used when the real file is missing (so the pipeline can be tested end-to-end).
Marginals (headcount per department/role, ~16% attrition) are calibrated to the public IBM data,
but the rows are random. Insights computed from it are NOT real findings.
"""
import argparse
import numpy as np
import pandas as pd
from config import SAMPLE_FILE

DEPT_ROLES = {
    "Sales": {"Sales Executive": 326, "Sales Representative": 83, "Manager": 37},
    "Research & Development": {"Research Scientist": 292, "Laboratory Technician": 259,
                               "Manufacturing Director": 145, "Healthcare Representative": 131,
                               "Research Director": 80, "Manager": 54},
    "Human Resources": {"Human Resources": 52, "Manager": 11},
}
ROLE_LEVEL = {"Sales Representative": 1, "Laboratory Technician": 1, "Research Scientist": 1.6,
              "Human Resources": 1.8, "Sales Executive": 2.3, "Healthcare Representative": 2.5,
              "Manufacturing Director": 3, "Manager": 4, "Research Director": 4.5}
LEVEL_INCOME = {1: 2900, 2: 5300, 3: 9700, 4: 15500, 5: 19000}


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


def generate(seed=42, target_rate=0.161, inject_issues=False):
    rng = np.random.default_rng(seed)
    dept, role = [], []
    for d, roles in DEPT_ROLES.items():
        for r, n in roles.items():
            dept += [d] * n
            role += [r] * n
    n = len(dept)
    dept, role = np.array(dept), np.array(role)
    level = np.clip(np.rint(rng.normal([ROLE_LEVEL[r] for r in role], 0.7)), 1, 5).astype(int)
    income = np.clip(np.array([LEVEL_INCOME[l] for l in level]) * rng.lognormal(0, 0.22, n), 1009, 19999).astype(int)
    age = np.clip(rng.normal(30 + 3 * level, 7), 18, 60).astype(int)
    twy = np.maximum(0, ((age - 18) * rng.uniform(0.3, 1.0, n)).astype(int))
    yac = np.minimum(twy, rng.gamma(1.5, 4.5, n).astype(int))
    yicr = np.minimum(yac, rng.gamma(1.5, 2.5, n).astype(int))
    yslp = np.minimum(yac, rng.gamma(1.1, 2.0, n).astype(int))
    ywcm = np.minimum(yac, rng.gamma(1.4, 2.5, n).astype(int))
    overtime = rng.random(n) < 0.283
    male = rng.random(n) < 0.6
    marital = rng.choice(["Married", "Single", "Divorced"], n, p=[0.46, 0.32, 0.22])
    travel = rng.choice(["Travel_Rarely", "Travel_Frequently", "Non-Travel"], n, p=[0.71, 0.19, 0.10])
    dist = np.clip(rng.gamma(1.6, 5.5, n).astype(int) + 1, 1, 29)
    jsat = rng.integers(1, 5, n)

    z = (1.35 * overtime + 0.45 * (marital == "Single") + 0.25 * (travel == "Travel_Frequently")
         - 0.20 * (jsat - 2.5) + 0.02 * (dist - 9) - 0.00022 * (income - 6500)
         - 0.08 * np.minimum(yac, 12) + 0.9 * (yac <= 1) + 0.9 * (role == "Sales Representative")
         + 0.30 * (dept == "Sales") + 0.2 * (dept == "Human Resources"))
    lo, hi = -10.0, 10.0
    for _ in range(60):  # bisection: pick the intercept that hits the target attrition rate
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _sigmoid(z + mid).mean() < target_rate else (lo, mid)
    attr = rng.random(n) < _sigmoid(z + (lo + hi) / 2)

    df = pd.DataFrame({
        "Age": age, "Attrition": np.where(attr, "Yes", "No"), "BusinessTravel": travel,
        "DailyRate": rng.integers(100, 1500, n), "Department": dept, "DistanceFromHome": dist,
        "Education": rng.integers(1, 6, n),
        "EducationField": rng.choice(["Life Sciences", "Medical", "Marketing", "Technical Degree", "Other",
                                      "Human Resources"], n, p=[.41, .32, .11, .09, .05, .02]),
        "EmployeeCount": 1, "EmployeeNumber": np.arange(1, n + 1),
        "EnvironmentSatisfaction": rng.integers(1, 5, n), "Gender": np.where(male, "Male", "Female"),
        "HourlyRate": rng.integers(30, 101, n), "JobInvolvement": rng.integers(1, 5, n), "JobLevel": level,
        "JobRole": role, "JobSatisfaction": jsat, "MaritalStatus": marital, "MonthlyIncome": income,
        "MonthlyRate": rng.integers(2000, 27000, n), "NumCompaniesWorked": rng.integers(0, 10, n),
        "Over18": "Y", "OverTime": np.where(overtime, "Yes", "No"),
        "PercentSalaryHike": rng.integers(11, 26, n), "PerformanceRating": rng.choice([3, 4], n, p=[.85, .15]),
        "RelationshipSatisfaction": rng.integers(1, 5, n), "StandardHours": 80,
        "StockOptionLevel": rng.integers(0, 4, n), "TotalWorkingYears": twy,
        "TrainingTimesLastYear": rng.integers(0, 7, n), "WorkLifeBalance": rng.integers(1, 5, n),
        "YearsAtCompany": yac, "YearsInCurrentRole": yicr, "YearsSinceLastPromotion": yslp,
        "YearsWithCurrManager": ywcm,
    })
    df = df.sample(frac=1, random_state=seed).reset_index(drop=True)
    df["EmployeeNumber"] = np.arange(1, n + 1)

    if inject_issues:  # used by tests / edge-case demo only
        df["YearsAtCompany"] = df["YearsAtCompany"].astype("float")
        df.loc[rng.choice(n, 15, replace=False), "YearsAtCompany"] = np.nan          # missing tenure
        idx = rng.choice(n, 6, replace=False)
        df.loc[idx, "MonthlyIncome"] = df.loc[idx, "MonthlyIncome"] * 8             # salary outliers
        df.loc[rng.choice(n, 1), "MonthlyIncome"] = -500                              # invalid salary
        extra = df.iloc[[0, 1, 2]].copy()
        extra["EmployeeNumber"] = [9001, 9002, 9003]
        extra["Department"] = ["Legal", "Data Science", "Data Science"]               # tiny departments
        extra["JobRole"] = ["Counsel", "Analyst", "Analyst"]
        extra["Attrition"] = ["Yes", "No", "Yes"]
        df = pd.concat([df, extra, df.iloc[[5]]], ignore_index=True)                  # + exact duplicate row
        df.loc[7, "Department"] = "  Sales "                                          # stray whitespace
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(SAMPLE_FILE))
    ap.add_argument("--inject-issues", action="store_true")
    a = ap.parse_args()
    out = generate(inject_issues=a.inject_issues)
    out.to_csv(a.out, index=False)
    print(f"Wrote {len(out)} synthetic rows -> {a.out}")
