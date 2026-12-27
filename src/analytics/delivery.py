"""Delivery-delay and review-score impact analysis (Milestone M6)."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def analyze_delivery_delays(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    order_reviews: pd.DataFrame,
    customers: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Investigate late delivery rates by state, seller, category, order size, and review scores."""
    delivered = orders.loc[
        orders["is_delivered"] & orders["order_delivered_customer_date"].notna()
    ].copy()
    delivered["is_late"] = (
        delivered["order_delivered_customer_date"].dt.date
        > delivered["order_estimated_delivery_date"].dt.date
    )
    delivered["delay_days"] = (
        pd.to_datetime(delivered["order_delivered_customer_date"].dt.date)
        - pd.to_datetime(delivered["order_estimated_delivery_date"].dt.date)
    ).dt.days
    delivered["delivery_days"] = (
        delivered["order_delivered_customer_date"] - delivered["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    delivered.loc[~delivered["is_valid_delivery_duration"], "delivery_days"] = pd.NA

    latest_reviews = order_reviews.loc[
        order_reviews["is_latest_order_review"], ["order_id", "review_score"]
    ]
    item_counts = (
        order_items.groupby("order_id", as_index=False)["order_item_id"]
        .count()
        .rename(columns={"order_item_id": "item_count"})
    )

    ord_enriched = (
        delivered.merge(customers[["customer_id", "customer_state"]], on="customer_id", how="left")
        .merge(latest_reviews, on="order_id", how="left")
        .merge(item_counts, on="order_id", how="left")
    )
    ord_enriched["item_count"] = ord_enriched["item_count"].fillna(0).astype(int)
    ord_enriched["order_size_band"] = ord_enriched["item_count"].map(
        lambda n: (
            "0_items"
            if n == 0
            else (
                "1_item"
                if n == 1
                else ("2_items" if n == 2 else ("3_items" if n == 3 else "4plus_items"))
            )
        )
    )

    def _agg_orders(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
        out = (
            df.groupby(group_col, as_index=False)
            .agg(
                delivered_orders=("order_id", "count"),
                late_orders=("is_late", "sum"),
                avg_delivery_days=("delivery_days", "mean"),
                avg_delay_days=("delay_days", "mean"),
                avg_review_score=("review_score", "mean"),
            )
            .sort_values("delivered_orders", ascending=False)
            .reset_index(drop=True)
        )
        out["late_delivery_rate"] = (out["late_orders"] / out["delivered_orders"]).round(6)
        out["avg_delivery_days"] = out["avg_delivery_days"].round(4)
        out["avg_delay_days"] = out["avg_delay_days"].round(4)
        out["avg_review_score"] = out["avg_review_score"].round(4)
        return out

    by_state = _agg_orders(ord_enriched, "customer_state")
    by_order_size = _agg_orders(ord_enriched, "order_size_band")

    # Seller and category slices at distinct order-seller / order-category grain
    items_deliv = order_items.merge(
        ord_enriched[["order_id", "is_late", "delivery_days", "delay_days", "review_score"]],
        on="order_id",
        how="inner",
    ).merge(
        products[["product_id", "product_category_name_english"]],
        on="product_id",
        how="left",
    )

    order_seller = items_deliv[
        ["order_id", "seller_id", "is_late", "delivery_days", "delay_days", "review_score"]
    ].drop_duplicates(subset=["order_id", "seller_id"])
    by_seller = _agg_orders(order_seller, "seller_id")

    order_cat = items_deliv[
        [
            "order_id",
            "product_category_name_english",
            "is_late",
            "delivery_days",
            "delay_days",
            "review_score",
        ]
    ].drop_duplicates(subset=["order_id", "product_category_name_english"])
    by_category = _agg_orders(order_cat, "product_category_name_english")

    ord_enriched["delivery_timeliness"] = ord_enriched["is_late"].map(
        {False: "On-Time", True: "Late"}
    )
    review_by_lateness = (
        ord_enriched.dropna(subset=["review_score"])
        .groupby("delivery_timeliness", as_index=False)
        .agg(
            orders_with_review=("order_id", "count"),
            avg_review_score=("review_score", "mean"),
            median_review_score=("review_score", "median"),
            share_1_star=("review_score", lambda s: float((s == 1).mean())),
            share_5_star=("review_score", lambda s: float((s == 5).mean())),
        )
    )
    review_by_lateness["avg_review_score"] = review_by_lateness["avg_review_score"].round(6)
    review_by_lateness["share_1_star"] = review_by_lateness["share_1_star"].round(6)
    review_by_lateness["share_5_star"] = review_by_lateness["share_5_star"].round(6)

    return {
        "by_state": by_state,
        "by_seller": by_seller,
        "by_category": by_category,
        "by_order_size": by_order_size,
        "review_by_lateness": review_by_lateness,
    }


def plot_delivery_figures(
    analysis: dict[str, pd.DataFrame],
    state_fig_path: Path,
    review_fig_path: Path,
) -> tuple[Path, Path]:
    """Generate late-rate by state and review-score by lateness charts."""
    state_fig_path.parent.mkdir(parents=True, exist_ok=True)
    top_states = analysis["by_state"].head(15).sort_values("late_delivery_rate", ascending=True)

    fig1, ax1 = plt.subplots(figsize=(9.5, 5.5))
    ax1.barh(
        top_states["customer_state"],
        top_states["late_delivery_rate"] * 100.0,
        color="#c0504d",
    )
    ax1.set_xlabel("Late Delivery Rate (%) — Date Level (D-13)")
    ax1.set_title("Late Delivery Rate Across Top 15 States by Volume (Observed)")
    fig1.tight_layout()
    fig1.savefig(state_fig_path, dpi=150)
    plt.close(fig1)

    rev = analysis["review_by_lateness"].sort_values("delivery_timeliness", ascending=False)
    fig2, ax2 = plt.subplots(figsize=(7, 4.5))
    bars = ax2.bar(
        rev["delivery_timeliness"],
        rev["avg_review_score"],
        color=["#2b6cb0", "#c53030"],
        width=0.5,
    )
    for bar, val in zip(bars, rev["avg_review_score"], strict=True):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.08,
            f"{val:.2f}",
            ha="center",
            fontweight="bold",
        )
    ax2.set_ylim(0, 5.2)
    ax2.set_ylabel("Mean Review Score (1-5)")
    ax2.set_title("Average Review Score: On-Time vs. Late Delivery (Observed)")
    fig2.tight_layout()
    fig2.savefig(review_fig_path, dpi=150)
    plt.close(fig2)
    return state_fig_path, review_fig_path
