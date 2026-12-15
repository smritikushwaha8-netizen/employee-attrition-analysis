# Power BI Build Guide (about 45 minutes)

A `.pbix` file can only be created inside **Power BI Desktop (Windows)**, so this guide, `measures.dax` and `attrition_theme.json` give you everything to build `EmployeeAttrition.pbix` quickly and get exactly the dashboard the project requires. Save the finished file as `powerbi/EmployeeAttrition.pbix`.

## 1. Load the data (choose ONE route)

**Route A - Oracle (matches the SQL deliverable):** Home > Get data > Oracle database. Enter your service name, choose **Import**, and select the six tables `fact_attrition`, `dim_department`, `dim_job_role`, `dim_demographics`, `dim_tenure_band`, `dim_salary_band`. (Needs the Oracle client / ODAC installed.)

**Route B - CSV (no Oracle needed):** Home > Get data > Text/CSV, load the same six files from `data/processed/star/`.

Both routes give identical numbers because the CSVs are the source of the Oracle load.

## 2. Model

Open Model view. Create these relationships (many-to-one, single direction, dimension filters fact):

| From (fact_attrition) | To |
|---|---|
| department_key | dim_department[department_key] |
| job_role_key | dim_job_role[job_role_key] |
| demographic_key | dim_demographics[demographic_key] |
| tenure_band_key | dim_tenure_band[tenure_band_key] |
| salary_band_key | dim_salary_band[salary_band_key] |

Then: set `dim_tenure_band[band_label]` and `dim_salary_band[band_label]` to **Sort by column > sort_order** so bands appear in natural order (Unknown last).

## 3. Measures

Copy every measure from `powerbi/measures.dax` into a table called `_Measures` (Home > Enter data, empty table, then New measure).

## 4. Theme

View > Themes > Browse for themes > `powerbi/attrition_theme.json`.

## 5. Page 1 "Overview" - layout and required slicers

| Visual | Fields | Notes |
|---|---|---|
| **Slicer: Department** (tile/dropdown) | `dim_department[department_name]` | REQUIRED slicer |
| **Slicer: Gender** (tile) | `dim_demographics[gender]` | REQUIRED slicer |
| 4 KPI cards | `Headcount`, `Leavers`, `Attrition Rate %`, `Avg Monthly Income` | |
| Clustered bar: by department | Axis `department_name`, Values `Attrition Rate (reliable)` | add `Company Attrition Rate %` as a constant line |
| Column: by tenure | Axis `dim_tenure_band[band_label]`, Values `Attrition Rate %` | includes the Unknown band |
| Column: by salary band | Axis `dim_salary_band[band_label]`, Values `Attrition Rate %` | |
| Column: overtime | Axis `fact_attrition[over_time]`, Values `Attrition Rate %` | supports Insight 2 |
| Card title | `Selection Summary` | shows what the slicers did |

Colour bars with **Format > Bars > Colors > fx > Field value > `Bar Colour`**.

Make the slicers filter every visual: select a slicer, Format > Edit interactions, confirm all visuals are set to *Filter*. Add `Sync slicers` (View > Sync slicers) so they also apply on Page 2.

## 6. Page 2 "Drill-down" - required drill-down

1. In the model, right-click `dim_job_role[department_name]` > **Create hierarchy**, drag `job_role_name` under it, name it `Department > Job Role`.
2. Add a bar chart with Axis = that hierarchy, Values = `Attrition Rate %`, tooltip = `Headcount`, `Leavers`, `Reliability Flag`. Turn on drill-down (the fork arrow) to go from department to job role.
3. Add a matrix: Rows `department_name`, Columns `band_label` (tenure), Values `Attrition Rate (reliable)`. Cells with fewer than 30 people stay blank by design.
4. Add a table: `department_name`, `Headcount`, `Leavers`, `Attrition Rate %`, `Reliability Flag`.

## 7. Page 3 "Insights" (optional but recommended)

Paste the 3 to 5 headline insights from `docs/insights_summary.md` into text boxes next to the matching visuals.

## 8. Acceptance checklist (tick before submitting)

- [ ] Total attrition rate card equals the value in `docs/attrition_verification.md`
- [ ] Department bars match the verification table (select each department, compare)
- [ ] Tenure columns match the verification table, including the Unknown band
- [ ] Department slicer and Gender slicer both change all visuals on Page 1
- [ ] Drill-down from department to job role works
- [ ] At least 3 insights are visible and each sits beside its chart
- [ ] File saved as `powerbi/EmployeeAttrition.pbix`; screenshots saved to `powerbi/screenshots/`
