# Employee Attrition Analysis

**Domain:** HR and education  |  **Tools:** Python (EDA), Oracle SQL, Power BI  |  **Dataset:** IBM HR Analytics Employee Attrition & Performance

Where is employee attrition highest by department, tenure and salary band, how reliable are those numbers, and what should HR act on first? This repo answers that with a verified pipeline: Python cleaning and EDA, an Oracle star schema with views, and a Power BI dashboard with Department and Gender slicers and drill-down.

> **Read this first - status of the data.** The real IBM CSV was not available when this project was built, so every chart and number currently in the repo comes from a **synthetic stand-in** with the same columns (clearly labelled in each report and chart). The pipeline is complete and tested; to get real results, follow Step 1 below and run one command.

## Quick start

```bash
pip install -r requirements.txt

# Step 1: download the real dataset (free Kaggle account):
#   "IBM HR Analytics Employee Attrition & Performance"  -> WA_Fn-UseC_-HR-Employee-Attrition.csv
#   place it at: data/raw/WA_Fn-UseC_-HR-Employee-Attrition.csv

python run_all.py                       # cleans, builds star schema, charts, insights, verification
python -m unittest discover -s tests -v # edge-case unit tests
```

With the real file, `docs/attrition_verification.md` also checks the published IBM figures (1,470 employees, 237 leavers, 16.12%).

## Project structure

```
data/raw/            real IBM CSV goes here (+ synthetic fallback)
data/processed/      cleaned file; star/ holds dimension, fact and Oracle staging CSVs
python/              clean_data.py, build_star.py, eda.py, verify_attrition.py, draw_star_schema.py
sql/                 01_ddl, 02_load_staging.ctl, 03_transform_load, 04_views, 05_analysis_queries, 06_data_quality_checks
powerbi/             build guide, measures.dax, theme (build EmployeeAttrition.pbix here)
docs/                problem statement + KPIs, star schema, data-quality reports, insights, verification
outputs/charts/      8 charts used as insight evidence
tests/               unit tests for the three required edge cases
run_all.py           one-command rebuild
```

## Oracle workflow

1. Run `python run_all.py` (creates `data/processed/star/stg_employee.csv`).
2. In SQL*Plus or SQL Developer, run `sql/01_ddl.sql` (tables, keys, indexes).
3. Load staging: `sqlldr userid=... control=sql/02_load_staging.ctl` from inside `data/processed/star/`, or use the SQL Developer **Import Data** wizard.
4. Run `sql/03_transform_load.sql` (dimensions and fact; ends with a PASS/FAIL row-count reconciliation).
5. Run `sql/04_views.sql`, then `sql/05_analysis_queries.sql` and `sql/06_data_quality_checks.sql`.

Compare the Oracle results with `docs/attrition_verification.md`; they must match.

## How edge cases are handled

| Edge case | Handling |
|---|---|
| Missing tenure | Row kept, `tenure_missing=1`, band `Unknown` (totals still reconcile) |
| Salary outliers | 1.5xIQR flag within job level; kept; capped copy only for averages; open-ended top salary band |
| Single-employee / tiny departments | n < 30 flagged `LOW SAMPLE`; Power BI shows blank instead of 0% or 100% |

Proof: `docs/data_quality_report_edge_case_demo.md` (deliberately corrupted test data) and `tests/test_edge_cases.py`.

## Deliverables checklist

| Deliverable | Where | Status |
|---|---|---|
| Problem statement and KPI definitions | `docs/problem_statement_kpis.md` | Done |
| ER / star-schema diagram | `docs/star_schema.png` | Done |
| Python cleaning script | `python/clean_data.py` | Done, tested |
| Oracle SQL (DDL, load, queries, views) | `sql/` | Written; run once in your Oracle to sign off (see note) |
| Power BI dashboard `.pbix` | `powerbi/` | **You build it** from the guide (about 45 min) |
| Data-quality report | `docs/data_quality_report.md` (+ edge-case demo) | Done (regenerates on real data) |
| Insights summary | `docs/insights_summary.md` | Done (regenerates on real data) |
| README | this file | Done |
| GitHub repository | see below | **You push it** |
| Demo video | `docs/demo_video_script.md` | **You record it** (script provided) |

**Verification note:** the SQL views, queries and checks were executed and reconciled on SQLite (same ANSI SQL), not on Oracle. The DDL, SQL*Loader file and transform script use Oracle syntax and need one real run in Oracle.

## Publish to GitHub

```bash
cd employee-attrition-analysis
git init && git add . && git commit -m "Employee attrition analysis: Python, Oracle SQL, Power BI"
git branch -M main
git remote add origin https://github.com/<your-username>/employee-attrition-analysis.git
git push -u origin main
```

Create the empty repository on github.com first. Add the `.pbix`, dashboard screenshots and the demo video link to this README before submitting.

## Limitations

Single snapshot (not annualised turnover); associations, not causes; the IBM data is fictional and published for learning.
