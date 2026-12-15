"""Verify attrition rates three independent ways, then run the SQL files on SQLite as a syntax/logic smoke test.

  A. MANUAL   - plain Python csv counting on the RAW file (no pandas, no cleaning code, own band logic)
  B. PANDAS   - groupby on the cleaned file
  C. SQL      - the reporting views from sql/04_views.sql executed on the star-schema CSVs (SQLite)
All three must agree for: overall, by department, by tenure band. If the real IBM file is used, the
result is also compared with the widely published IBM figures (1470 employees, 237 leavers).
Note: Oracle itself is not available here. SQLite runs the same ANSI SQL, which is why the project SQL avoids
Oracle-only functions in the view/query files. Run the .sql files in Oracle for the final sign-off.
"""
import csv
import re
import sqlite3
import sys
import pandas as pd
from config import RAW_FILE, SAMPLE_FILE, CLEAN_FILE, STAR_DIR, SQL_DIR, DOCS_DIR


def manual_counts(raw_path):
    """Pure-python tallies straight from the raw CSV."""
    seen, tot = set(), {"n": 0, "y": 0}
    dept, ten = {}, {}

    def tenure_band(v):
        if v is None or v == "":
            return "Unknown"
        v = float(v)
        return ("0-1 yrs" if v < 2 else "2-4 yrs" if v < 5 else "5-9 yrs" if v < 10
                else "10-19 yrs" if v < 20 else "20+ yrs")

    with open(raw_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            emp = row["EmployeeNumber"].strip()
            att = row["Attrition"].strip().title()
            if emp in seen or att not in ("Yes", "No"):
                continue
            seen.add(emp)
            left = 1 if att == "Yes" else 0
            tot["n"] += 1
            tot["y"] += left
            for store, key in ((dept, row["Department"].strip() or "Unknown"),
                               (ten, tenure_band(row["YearsAtCompany"].strip()))):
                n, y = store.get(key, (0, 0))
                store[key] = (n + 1, y + left)
    return tot, dept, ten


def pandas_counts(clean_path):
    df = pd.read_csv(clean_path, keep_default_na=False, na_values=[""])
    f = lambda col: {k: (int(g.shape[0]), int(g["is_attrited"].sum())) for k, g in df.groupby(col)}
    return {"n": len(df), "y": int(df["is_attrited"].sum())}, f("department"), f("tenure_band")


def sqlite_db():
    con = sqlite3.connect(":memory:")
    for name in ["dim_department", "dim_job_role", "dim_demographics", "dim_tenure_band", "dim_salary_band",
                 "fact_attrition", "stg_employee"]:
        pd.read_csv(STAR_DIR / f"{name}.csv").to_sql(name, con, index=False)
    return con


def run_sql_file(con, path, translate_views=False):
    """Execute every statement of a .sql file on SQLite. Returns list of (statement, rows)."""
    text = re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8"))   # strip comments first
    if translate_views:  # SQLite has no CREATE OR REPLACE VIEW
        text = re.sub(r"CREATE OR REPLACE VIEW (\w+)", r"DROP VIEW IF EXISTS \1;\nCREATE VIEW \1", text)
    out = []
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        out.append((stmt, con.execute(stmt).fetchall()))
    return out


def main(raw_path=None):
    raw_path = raw_path or (RAW_FILE if RAW_FILE.exists() else SAMPLE_FILE)
    real = raw_path == RAW_FILE
    problems, lines = [], []

    (m_tot, m_dept, m_ten) = manual_counts(raw_path)
    (p_tot, p_dept, p_ten) = pandas_counts(CLEAN_FILE)

    con = sqlite_db()
    run_sql_file(con, SQL_DIR / "04_views.sql", translate_views=True)
    s_dept = {r[0]: (r[1], r[2]) for r in con.execute("SELECT department_name, headcount, leavers FROM vw_attrition_by_department")}
    s_ten = {r[0]: (r[1], r[2]) for r in con.execute("SELECT tenure_band, headcount, leavers FROM vw_attrition_by_tenure")}
    k = con.execute("SELECT headcount, leavers, attrition_rate_pct FROM vw_kpi_overview").fetchone()
    s_tot = {"n": k[0], "y": k[1]}

    def compare(title, m, p, s):
        lines.append(f"\n### {title}\n\n| Group | Manual (n / leavers / rate) | Pandas | SQL view | Match |\n|---|---|---|---|---|")
        for key in sorted(set(m) | set(p) | set(s)):
            vals = [d.get(key) for d in (m, p, s)]
            ok = vals[0] == vals[1] == vals[2]
            if not ok:
                problems.append(f"{title}: {key} -> {vals}")
            fmt = lambda v: "missing" if v is None else f"{v[0]} / {v[1]} / {100 * v[1] / v[0]:.2f}%"
            lines.append(f"| {key} | {fmt(vals[0])} | {fmt(vals[1])} | {fmt(vals[2])} | {'PASS' if ok else 'FAIL'} |")

    compare("By department", m_dept, p_dept, s_dept)
    compare("By tenure band", m_ten, p_ten, s_ten)
    ov = [(m_tot["n"], m_tot["y"]), (p_tot["n"], p_tot["y"]), (s_tot["n"], s_tot["y"])]
    ov_ok = ov[0] == ov[1] == ov[2]
    if not ov_ok:
        problems.append(f"Overall: {ov}")

    # smoke-test the analysis queries and DQ checks
    q_ok = True
    try:
        res = run_sql_file(con, SQL_DIR / "05_analysis_queries.sql")
        dq = run_sql_file(con, SQL_DIR / "06_data_quality_checks.sql")
        fails = [r for _, rows in dq for r in rows if "FAIL" in r]
        if fails:
            q_ok = False
            problems.append(f"SQL data-quality checks failed: {fails}")
    except sqlite3.Error as e:
        q_ok, res, dq = False, [], []
        problems.append(f"SQL error: {e}")

    bench = ""
    if real:
        exp = {"n": 1470, "y": 237}
        b_ok = (p_tot["n"], p_tot["y"]) == (exp["n"], exp["y"]) and \
               p_dept.get("Sales") == (446, 92) and p_dept.get("Research & Development") == (961, 133) \
               and p_dept.get("Human Resources") == (63, 12)
        bench = (f"\n## Published IBM benchmark\n\nExpected 1470 employees / 237 leavers (16.12%); Sales 92/446, "
                 f"R&D 133/961, HR 12/63. Result: **{'PASS' if b_ok else 'FAIL'}**\n")
        if not b_ok:
            problems.append("IBM published benchmark mismatch")

    banner = "" if real else ("> **Run on SYNTHETIC demo data.** The checks prove the pipeline is consistent; "
                              "they are not a statement about the real IBM dataset.\n\n")
    status = "PASS" if not problems else "FAIL"
    head = (f"# Attrition Rate Verification\n\n{banner}Source: `{raw_path.name}`  |  Overall result: **{status}**\n\n"
            f"| Overall | Employees | Leavers | Rate |\n|---|---|---|---|\n"
            f"| Manual (raw CSV, plain Python) | {ov[0][0]} | {ov[0][1]} | {100 * ov[0][1] / ov[0][0]:.2f}% |\n"
            f"| Pandas (cleaned file) | {ov[1][0]} | {ov[1][1]} | {100 * ov[1][1] / ov[1][0]:.2f}% |\n"
            f"| SQL view vw_kpi_overview | {ov[2][0]} | {ov[2][1]} | {k[2]:.2f}% |\n\n"
            f"SQL smoke test: {len(res)} analysis queries and {len(dq)} data-quality checks executed - "
            f"**{'PASS' if q_ok else 'FAIL'}**\n")
    DOCS_DIR.mkdir(exist_ok=True)
    (DOCS_DIR / "attrition_verification.md").write_text(head + "\n".join(lines) + "\n" + bench, encoding="utf-8")
    print(f"Verification: {status}  (overall {ov[0][1]}/{ov[0][0]} = {100 * ov[0][1] / ov[0][0]:.2f}%)")
    for p in problems:
        print("  PROBLEM:", p)
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
