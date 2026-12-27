"""Customer RFM segmentation with rule-based frequency bands (Milestone M6, KPI #21)."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _assign_quintiles(series: pd.Series, *, ascending: bool) -> pd.Series:
    """Assign 1..5 quintile scores deterministically via rank-based qcut."""
    ranked = series.rank(method="first", ascending=ascending)
    return (pd.qcut(ranked, q=5, labels=[1, 2, 3, 4, 5])).astype(int)


def compute_rfm(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
    customers: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute per-customer RFM table and segment summary.

    Frequency is ~97% single-order customers, so `f_score` and `frequency_band`
    use explicit rule-based bands (`1_order`, `2_orders`, `3plus_orders`) instead
    of collapsing quintiles.
    """
    orders_cust = orders.merge(
        customers[["customer_id", "customer_unique_id"]], on="customer_id", how="inner"
    )
    valid_orders = orders_cust.loc[orders_cust["is_revenue_order"]].copy()
    reference_date = valid_orders["order_purchase_timestamp"].max().date() + pd.Timedelta(days=1)

    item_totals = (
        order_items.groupby("order_id", as_index=False)["price"]
        .sum()
        .rename(columns={"price": "order_price_total"})
    )
    orders_with_rev = valid_orders.merge(item_totals, on="order_id", how="left")
    orders_with_rev["order_price_total"] = orders_with_rev["order_price_total"].fillna(0.0)

    rfm = orders_with_rev.groupby("customer_unique_id", as_index=False).agg(
        last_purchase_ts=("order_purchase_timestamp", "max"),
        frequency_orders=("order_id", "nunique"),
        monetary_revenue=("order_price_total", "sum"),
    )
    rfm["recency_days"] = (
        pd.Timestamp(reference_date) - pd.to_datetime(rfm["last_purchase_ts"].dt.date)
    ).dt.days.astype(int)
    rfm["monetary_revenue"] = rfm["monetary_revenue"].round(2)

    # Sort deterministically before rank-based quintiles (5 = best/most recent/highest spend)
    rfm = rfm.sort_values("customer_unique_id").reset_index(drop=True)
    rfm["r_score"] = _assign_quintiles(rfm["recency_days"], ascending=False)
    rfm["m_score"] = _assign_quintiles(rfm["monetary_revenue"], ascending=True)

    rfm["frequency_band"] = rfm["frequency_orders"].map(
        lambda x: "1_order" if x == 1 else ("2_orders" if x == 2 else "3plus_orders")
    )
    rfm["f_score"] = rfm["frequency_orders"].map(lambda x: 1 if x == 1 else (3 if x == 2 else 5))

    def _segment(row: pd.Series) -> str:
        r_val = int(row["r_score"])
        f_orders = int(row["frequency_orders"])
        m_val = int(row["m_score"])
        if r_val >= 4 and f_orders >= 2 and m_val >= 4:
            return "Champions / Loyal Repeaters"
        if f_orders >= 2:
            return "Repeat Customers"
        if r_val >= 4 and m_val >= 4:
            return "Recent High-Spend One-Time"
        if r_val >= 4:
            return "Recent One-Time"
        if r_val <= 2 and m_val >= 4:
            return "At-Risk High-Spend"
        if r_val <= 2:
            return "Dormant One-Time"
        return "Mid-Recency One-Time"

    rfm["rfm_segment"] = rfm.apply(_segment, axis=1)
    rfm["reference_date"] = reference_date

    rfm_out = rfm[
        [
            "customer_unique_id",
            "recency_days",
            "frequency_orders",
            "frequency_band",
            "monetary_revenue",
            "r_score",
            "f_score",
            "m_score",
            "rfm_segment",
            "reference_date",
        ]
    ].copy()

    total_customers = max(len(rfm_out), 1)
    total_revenue = max(float(rfm_out["monetary_revenue"].sum()), 1e-9)
    summary = (
        rfm_out.groupby("rfm_segment", as_index=False)
        .agg(
            customers=("customer_unique_id", "count"),
            orders=("frequency_orders", "sum"),
            revenue=("monetary_revenue", "sum"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency_orders=("frequency_orders", "mean"),
            avg_monetary_brl=("monetary_revenue", "mean"),
        )
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    summary["customer_share"] = (summary["customers"] / total_customers).round(6)
    summary["revenue_share"] = (summary["revenue"] / total_revenue).round(6)
    summary["avg_recency_days"] = summary["avg_recency_days"].round(2)
    summary["avg_frequency_orders"] = summary["avg_frequency_orders"].round(4)
    summary["avg_monetary_brl"] = summary["avg_monetary_brl"].round(2)
    return rfm_out, summary


def plot_rfm_segments(summary: pd.DataFrame, output_path: Path) -> Path:
    """Save horizontal bar chart comparing RFM segment customer share vs revenue share."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ordered = summary.sort_values("revenue", ascending=True)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    y_pos = range(len(ordered))
    height = 0.38
    ax.barh(
        [y + height / 2 for y in y_pos],
        ordered["revenue_share"] * 100.0,
        height=height,
        label="Revenue Share (%)",
        color="#1f4e78",
    )
    ax.barh(
        [y - height / 2 for y in y_pos],
        ordered["customer_share"] * 100.0,
        height=height,
        label="Customer Share (%)",
        color="#7fa6c9",
    )
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(ordered["rfm_segment"].tolist())
    ax.set_xlabel("Share (%)")
    ax.set_title("Customer RFM Segments: Customer Share vs. Revenue Share (Observed/Derived)")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path
