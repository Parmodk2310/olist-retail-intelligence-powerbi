"""Monthly cohort retention matrix matching SQL `dwh.v_cohort_retention` (KPI #22)."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import pandas as pd
import seaborn as sns

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def compute_cohort_retention(
    orders: pd.DataFrame,
    customers: pd.DataFrame,
) -> pd.DataFrame:
    """Compute monthly first-purchase cohort retention matrix across valid orders.

    Matches `sql/views/05_v_cohort_retention.sql` identically (`cohort_month`,
    `month_offset`, `cohort_size`, `active_customers`, `retention_rate`).
    """
    valid = orders.loc[
        orders["is_revenue_order"], ["order_id", "customer_id", "order_purchase_timestamp"]
    ]
    merged = valid.merge(
        customers[["customer_id", "customer_unique_id"]], on="customer_id", how="inner"
    )
    merged["activity_month"] = merged["order_purchase_timestamp"].dt.to_period("M")

    first_month = (
        merged.groupby("customer_unique_id", as_index=False)["activity_month"]
        .min()
        .rename(columns={"activity_month": "cohort_month"})
    )
    activity = (
        merged[["customer_unique_id", "activity_month"]]
        .drop_duplicates()
        .merge(first_month, on="customer_unique_id", how="inner")
    )
    activity["month_offset"] = (
        (activity["activity_month"].dt.year - activity["cohort_month"].dt.year) * 12
        + (activity["activity_month"].dt.month - activity["cohort_month"].dt.month)
    ).astype(int)

    cohort_sizes = (
        first_month.groupby("cohort_month", as_index=False)["customer_unique_id"]
        .nunique()
        .rename(columns={"customer_unique_id": "cohort_size"})
    )
    counts = (
        activity.groupby(["cohort_month", "month_offset"], as_index=False)["customer_unique_id"]
        .nunique()
        .rename(columns={"customer_unique_id": "active_customers"})
    )
    matrix = counts.merge(cohort_sizes, on="cohort_month", how="inner")
    matrix["retention_rate"] = (matrix["active_customers"] / matrix["cohort_size"]).round(6)
    matrix["cohort_month"] = matrix["cohort_month"].astype(str)
    return (
        matrix[
            ["cohort_month", "month_offset", "cohort_size", "active_customers", "retention_rate"]
        ]
        .sort_values(["cohort_month", "month_offset"])
        .reset_index(drop=True)
    )


def plot_cohort_heatmap(cohort_df: pd.DataFrame, output_path: Path) -> Path:
    """Render a cohort retention heatmap for post-purchase months (offset >= 1)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    dense = cohort_df.loc[
        (cohort_df["cohort_month"] >= "2017-02")
        & (cohort_df["cohort_month"] <= "2018-07")
        & (cohort_df["month_offset"] >= 1)
        & (cohort_df["month_offset"] <= 12)
    ]
    pivot = (
        dense.pivot(index="cohort_month", columns="month_offset", values="retention_rate") * 100.0
    )

    fig, ax = plt.subplots(figsize=(11, 6.5))
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".2f",
        cmap="Blues",
        cbar_kws={"label": "Retention Rate (%)"},
        ax=ax,
    )
    ax.set_title("Monthly Cohort Retention (% of Cohort Repeating, Months 1-12; Observed)")
    ax.set_xlabel("Months After First Purchase")
    ax.set_ylabel("Cohort Month")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path
