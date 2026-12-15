"""Exploratory analysis: produces charts in outputs/charts/ and docs/insights_summary.md.

Every number in the insights document is computed from the cleaned data at run time, so re-running on the
real IBM file regenerates all text and charts. Groups with n < MIN_GROUP_N are greyed out and labelled.
"""
import json
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from config import CLEAN_FILE, CHART_DIR, DOCS_DIR, META_FILE, MIN_GROUP_N, TENURE_BANDS, SALARY_BANDS, UNKNOWN

RED, BLUE, GREY = "#C0392B", "#2E6DA4", "#B0B7BF"


def band_order(bands, present):
    order = [b[0] for b in bands] + [UNKNOWN]
    return [b for b in order if b in present]


def rate_table(df, by, order=None):
    g = df.groupby(by).agg(headcount=("is_attrited", "size"), leavers=("is_attrited", "sum")).reset_index()
    g["rate"] = 100 * g["leavers"] / g["headcount"]
    g["low_sample"] = g["headcount"] < MIN_GROUP_N
    if order is not None:
        g[by] = pd.Categorical(g[by], categories=order, ordered=True)
        g = g.sort_values(by)
    return g


def footnote(fig, synthetic):
    txt = "SYNTHETIC demo data - not real findings" if synthetic else "Source: IBM HR Analytics dataset"
    fig.text(0.99, 0.01, txt, ha="right", va="bottom", fontsize=7, color="#888")


def bar(g, by, title, fname, overall, synthetic, horizontal=False):
    fig, ax = plt.subplots(figsize=(8, 4.6) if not horizontal else (8, 0.55 * len(g) + 2))
    colors = [GREY if low else (RED if r > overall else BLUE) for r, low in zip(g["rate"], g["low_sample"])]
    labels = g[by].astype(str)
    if horizontal:
        ax.barh(labels, g["rate"], color=colors)
        ax.invert_yaxis()
        ax.axvline(overall, color="#333", ls="--", lw=1)
        for i, (r, n, low) in enumerate(zip(g["rate"], g["headcount"], g["low_sample"])):
            ax.text(r + 0.4, i, f"{r:.1f}%  (n={n}{', low sample' if low else ''})", va="center", fontsize=8)
        ax.set_xlabel("Attrition rate (%)")
        ax.set_xlim(0, max(g["rate"]) * 1.35)
    else:
        ax.bar(labels, g["rate"], color=colors)
        ax.axhline(overall, color="#333", ls="--", lw=1)
        ax.text(len(g) - 0.5, overall + 0.4, f"Company {overall:.1f}%", ha="right", fontsize=8)
        for i, (r, n, low) in enumerate(zip(g["rate"], g["headcount"], g["low_sample"])):
            ax.text(i, r + 0.4, f"{r:.1f}%\nn={n}" + ("\nlow sample" if low else ""), ha="center", fontsize=8)
        ax.set_ylabel("Attrition rate (%)")
        ax.set_ylim(0, max(g["rate"]) * 1.35)
    ax.set_title(title, fontsize=11, loc="left", fontweight="bold")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    footnote(fig, synthetic)
    fig.tight_layout()
    fig.savefig(CHART_DIR / fname, dpi=150)
    plt.close(fig)


def two_prop_p(y1, n1, y2, n2):
    """Two-sided p-value of a two-proportion z-test (pure math, no scipy)."""
    p = (y1 + y2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return math.erfc(abs((y1 / n1 - y2 / n2) / se) / math.sqrt(2)) if se else float("nan")


def main():
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads(META_FILE.read_text()) if META_FILE.exists() else {}
    synthetic = meta.get("data_source", "SYNTHETIC") == "SYNTHETIC"
    df = pd.read_csv(CLEAN_FILE, keep_default_na=False, na_values=[""])
    overall = 100 * df["is_attrited"].mean()

    dept = rate_table(df, "department").sort_values("rate", ascending=False)
    ten = rate_table(df, "tenure_band", band_order(TENURE_BANDS, set(df["tenure_band"])))
    sal = rate_table(df, "salary_band", band_order(SALARY_BANDS, set(df["salary_band"])))
    ot = rate_table(df, "over_time").sort_values("over_time", ascending=False)
    gen = rate_table(df, "gender")
    role = rate_table(df.assign(role=df["department"] + " - " + df["job_role"]), "role").sort_values("rate", ascending=False)

    bar(dept, "department", "Attrition rate by department", "01_attrition_by_department.png", overall, synthetic)
    bar(ten, "tenure_band", "Attrition rate by tenure band (years at company)", "02_attrition_by_tenure.png", overall, synthetic)
    bar(sal, "salary_band", "Attrition rate by monthly salary band", "03_attrition_by_salary_band.png", overall, synthetic)
    bar(ot, "over_time", "Attrition rate: overtime vs no overtime", "04_attrition_by_overtime.png", overall, synthetic)
    bar(gen, "gender", "Attrition rate by gender", "05_attrition_by_gender.png", overall, synthetic)
    bar(role, "role", "Attrition rate by job role (grey = fewer than 30 employees)", "06_attrition_by_job_role.png",
        overall, synthetic, horizontal=True)

    # heatmap: department x tenure band, low-sample cells hatched grey
    piv_r = df.pivot_table(index="department", columns="tenure_band", values="is_attrited", aggfunc="mean") * 100
    piv_n = df.pivot_table(index="department", columns="tenure_band", values="is_attrited", aggfunc="size")
    cols = band_order(TENURE_BANDS, set(piv_r.columns))
    piv_r, piv_n = piv_r[cols], piv_n[cols]
    fig, ax = plt.subplots(figsize=(8, 0.9 * len(piv_r) + 2))
    ax.imshow(np.ma.masked_where(piv_n.values < MIN_GROUP_N, piv_r.values), cmap="Reds", aspect="auto")
    ax.set_xticks(range(len(cols)), cols)
    ax.set_yticks(range(len(piv_r)), piv_r.index)
    for i in range(piv_r.shape[0]):
        for j in range(piv_r.shape[1]):
            low = piv_n.iloc[i, j] < MIN_GROUP_N
            ax.text(j, i, "n<30" if low else f"{piv_r.iloc[i, j]:.0f}%\nn={int(piv_n.iloc[i, j])}",
                    ha="center", va="center", fontsize=8, color="#666" if low else "black")
    ax.set_title("Attrition rate: department x tenure (drill-down view)", fontsize=11, loc="left", fontweight="bold")
    footnote(fig, synthetic)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "07_heatmap_department_x_tenure.png", dpi=150)
    plt.close(fig)

    # salary outliers box plot (shows why outliers are flagged, not deleted)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    lv = sorted(df["job_level"].dropna().unique())
    ax.boxplot([df.loc[df.job_level == l, "monthly_income"].dropna() for l in lv], tick_labels=[f"Level {int(l)}" for l in lv])
    ax.set_ylabel("Monthly income")
    ax.set_title("Monthly income by job level (dots = flagged outliers)", fontsize=11, loc="left", fontweight="bold")
    footnote(fig, synthetic)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "08_salary_outliers_boxplot.png", dpi=150)
    plt.close(fig)

    # ---------- insights (all numbers computed) ----------
    ok = lambda g: g[~g["low_sample"]]
    t_ok, s_ok = ok(ten[ten["tenure_band"] != UNKNOWN]), ok(sal[sal["salary_band"] != UNKNOWN])
    t_hi, t_lo = t_ok.loc[t_ok["rate"].idxmax()], t_ok.loc[t_ok["rate"].idxmin()]
    s_hi, s_lo = s_ok.loc[s_ok["rate"].idxmax()], s_ok.loc[s_ok["rate"].idxmin()]
    ot_y, ot_n = ot[ot["over_time"] == "Yes"].iloc[0], ot[ot["over_time"] == "No"].iloc[0]
    d_hi = ok(dept).iloc[0]
    r_hi = ok(role).iloc[0]
    male, female = gen[gen["gender"] == "Male"], gen[gen["gender"] == "Female"]
    gp = (two_prop_p(int(male.leavers.iloc[0]), int(male.headcount.iloc[0]), int(female.leavers.iloc[0]),
                     int(female.headcount.iloc[0])) if len(male) and len(female) else float("nan"))
    top_gender = gen.loc[gen["rate"].idxmax()]
    low_ct = int(df["low_sample_flag"].sum())

    banner = ("> **These numbers come from SYNTHETIC demo data** (the real IBM CSV was not present when this ran). "
              "Re-run `python run_all.py` after placing the real file in `data/raw/` and this document regenerates.\n\n"
              if synthetic else "")
    md = f"""# Insights Summary

{banner}Company-wide attrition: **{overall:.1f}%** ({int(df.is_attrited.sum())} of {len(df)} employees). Groups with fewer than {MIN_GROUP_N} employees are excluded from the conclusions below.

## Insight 1 - Tenure: attrition is concentrated in the {t_hi['tenure_band']} band
- {t_hi['tenure_band']}: **{t_hi['rate']:.1f}%** (n={int(t_hi['headcount'])}) vs {t_lo['tenure_band']}: **{t_lo['rate']:.1f}%** (n={int(t_lo['headcount'])}) - a {t_hi['rate'] / t_lo['rate']:.1f}x gap.
- Chart: `outputs/charts/02_attrition_by_tenure.png`, drill-down: `07_heatmap_department_x_tenure.png`
- Action: put the retention effort (onboarding, 30/60/90-day check-ins, mentoring) where exits actually happen.

## Insight 2 - Overtime is the strongest single behavioural signal
- With overtime: **{ot_y['rate']:.1f}%** (n={int(ot_y['headcount'])}) vs without: **{ot_n['rate']:.1f}%** (n={int(ot_n['headcount'])}) - {ot_y['rate'] / ot_n['rate']:.1f}x higher.
- Chart: `outputs/charts/04_attrition_by_overtime.png`
- Action: cap sustained overtime; review workload in the departments with the highest overtime share.

## Insight 3 - Pay: attrition falls as salary rises
- {s_hi['salary_band']}: **{s_hi['rate']:.1f}%** vs {s_lo['salary_band']}: **{s_lo['rate']:.1f}%**.
- Chart: `outputs/charts/03_attrition_by_salary_band.png`
- Action: benchmark pay in the {s_hi['salary_band']} band; salary outliers do not distort this view because bands are fixed-width and the top band is open-ended.

## Insight 4 - Department and role hot-spots
- Highest-attrition department: **{d_hi['department']}** at **{d_hi['rate']:.1f}%** ({d_hi['rate'] - overall:+.1f} pp vs company).
- Highest-attrition role (n >= {MIN_GROUP_N}): **{r_hi['role']}** at **{r_hi['rate']:.1f}%**.
- Charts: `01_attrition_by_department.png`, `06_attrition_by_job_role.png`

## Insight 5 - Gender: {"a statistically significant gap" if gp < 0.05 else "no statistically significant gap"}
- {top_gender['gender']} {top_gender['rate']:.1f}% vs company {overall:.1f}%; two-proportion z-test p = {gp:.3f} ({"significant" if gp < 0.05 else "not significant"} at 5%).
- Chart: `outputs/charts/05_attrition_by_gender.png`
- Use the Gender slicer in Power BI to confirm that Insights 1-3 hold for both groups.

## Edge cases and how they affected results
- Missing tenure: {int(df.tenure_missing.sum())} rows (kept, shown as `Unknown` band).
- Salary outliers flagged: {int(df.is_salary_outlier.sum())} rows (kept; see `08_salary_outliers_boxplot.png`).
- Employees in groups smaller than {MIN_GROUP_N} (department level): {low_ct} (rate shown as LOW SAMPLE, never used for conclusions).

## Limitations
Association is not causation: overtime, pay and tenure are correlated with each other, and this is a one-time snapshot. Use the findings to target investigation and pilots, not as proof of cause.
"""
    (DOCS_DIR / "insights_summary.md").write_text(md, encoding="utf-8")
    print("Charts written:", len(list(CHART_DIR.glob("*.png"))), "| insights_summary.md written")


if __name__ == "__main__":
    main()
