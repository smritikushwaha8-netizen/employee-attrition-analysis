"""Draw the star-schema diagram to docs/star_schema.png."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from config import DOCS_DIR

FACT = ("fact_attrition  (grain: 1 row per employee)",
        ["PK employee_number", "FK department_key", "FK job_role_key", "FK demographic_key", "FK tenure_band_key",
         "FK salary_band_key", "attrition_flag (0/1)  <- measure", "age, monthly_income, years_at_company",
         "job_level, job_satisfaction, work_life_balance", "over_time, business_travel (degenerate)",
         "is_salary_outlier, tenure_missing (DQ flags)"])
DIMS = {
    "dim_department": (["PK department_key", "department_name"], (0.5, 8.4)),
    "dim_job_role": (["PK job_role_key", "department_name", "job_role_name"], (0.5, 4.3)),
    "dim_demographics": (["PK demographic_key", "gender  <- slicer", "marital_status", "age_band"], (0.5, 0.0)),
    "dim_tenure_band": (["PK tenure_band_key", "band_label", "min_years / max_years_exclusive", "sort_order"], (10.3, 6.4)),
    "dim_salary_band": (["PK salary_band_key", "band_label", "min_income / max_income_exclusive", "sort_order"], (10.3, 1.4)),
}


def box(ax, x, y, w, title, rows, color):
    h = 0.95 + 0.42 * len(rows)
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", fc="white", ec=color, lw=2))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.6), w, 0.6, boxstyle="round,pad=0.02", fc=color, ec=color))
    ax.text(x + w / 2, y + h - 0.3, title, ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    for i, r in enumerate(rows):
        ax.text(x + 0.15, y + h - 0.95 - 0.42 * i, r, va="center", fontsize=8)
    return (x, y, w, h)


def main():
    fig, ax = plt.subplots(figsize=(13, 9))
    ax.set_xlim(0, 15.5)
    ax.set_ylim(-0.5, 10.5)
    ax.axis("off")
    fx, fy, fw, fh = box(ax, 5.0, 2.6, 5.0, FACT[0], FACT[1], "#C0392B")
    centers = {}
    for name, (rows, (x, y)) in DIMS.items():
        centers[name] = box(ax, x, y, 4.3 if x < 5 else 4.7, name, rows, "#2E6DA4")
    for name, (x, y, w, h) in centers.items():
        sx = x + w if x < 5 else x
        ty = min(max(y + h / 2, fy + 0.6), fy + fh - 0.6)
        ax.annotate("", xy=(fx if x < 5 else fx + fw, ty), xytext=(sx, y + h / 2),
                    arrowprops=dict(arrowstyle="-|>", color="#555", lw=1.3))
        ax.text((sx + (fx if x < 5 else fx + fw)) / 2, (y + h / 2 + ty) / 2 + 0.2, "1 : *", fontsize=8, color="#555")
    ax.set_title("Star schema - Employee Attrition Analysis (Oracle / Power BI)", fontsize=13, fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(DOCS_DIR / "star_schema.png", dpi=150)
    plt.close(fig)
    print("Wrote docs/star_schema.png")


if __name__ == "__main__":
    main()
