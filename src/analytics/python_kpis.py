"""Pure Python implementations of headline KPIs matching `docs/KPI_DEFINITIONS.md`."""

from __future__ import annotations

import pandas as pd


def compute_headline_kpis(processed_tables: dict[str, pd.DataFrame]) -> dict[str, float | int]:
    """Compute headline KPIs directly from cleaned `data/processed` tables.

    Implements the exact definitions in `docs/KPI_DEFINITIONS.md` and `docs/DECISIONS.md`
    (D-02, D-03, D-06, D-13, D-14).
    """
    orders = processed_tables["orders"]
    customers = processed_tables["customers"]
    items = processed_tables["order_items"]
    reviews = processed_tables["order_reviews"]

    orders_cust = orders.merge(
        customers[["customer_id", "customer_unique_id"]], on="customer_id", how="inner"
    )
    items_enriched = items.merge(
        orders_cust[["order_id", "customer_unique_id", "is_revenue_order", "is_delivered"]],
        on="order_id",
        how="inner",
    )

    valid_items = items_enriched.loc[items_enriched["is_revenue_order"]]
    delivered_items = items_enriched.loc[items_enriched["is_delivered"]]

    total_revenue = round(float(valid_items["price"].sum()), 2)
    gmv = round(float((valid_items["price"] + valid_items["freight_value"]).sum()), 2)
    delivered_revenue = round(float(delivered_items["price"].sum()), 2)
    total_orders = int(valid_items["order_id"].nunique())
    unique_customers = int(valid_items["customer_unique_id"].nunique())
    average_order_value = round(total_revenue / total_orders, 2) if total_orders > 0 else 0.0

    # KPI-13: Repeat Customer Rate from valid orders (fact_orders grain)
    valid_orders = orders_cust.loc[orders_cust["is_revenue_order"]]
    orders_per_customer = valid_orders.groupby("customer_unique_id")["order_id"].nunique()
    repeat_customer_rate = (
        float((orders_per_customer >= 2).sum()) / float(len(orders_per_customer))
        if len(orders_per_customer) > 0
        else 0.0
    )

    # KPI-14, KPI-15, KPI-16: Delivery metrics (D-13 date-level late, D-16 is_late_known)
    delivered_orders = orders.loc[orders["is_delivered"]].copy()
    valid_dur = delivered_orders.loc[
        delivered_orders["is_valid_delivery_duration"]
        & delivered_orders["order_delivered_customer_date"].notna()
    ]
    delivery_days = (
        valid_dur["order_delivered_customer_date"] - valid_dur["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    avg_delivery_days = float(delivery_days.mean())

    orders_timeliness = orders.copy()
    orders_timeliness["is_late_known"] = (
        orders_timeliness["is_delivered"]
        & orders_timeliness["order_delivered_customer_date"].notna()
    )
    known_late_orders = orders_timeliness.loc[orders_timeliness["is_late_known"]].copy()
    known_late_orders["is_late"] = (
        known_late_orders["order_delivered_customer_date"].dt.date
        > known_late_orders["order_estimated_delivery_date"].dt.date
    )
    late_delivery_rate = (
        float(known_late_orders["is_late"].sum()) / float(len(known_late_orders))
        if len(known_late_orders) > 0
        else 0.0
    )

    delay_days = (
        pd.to_datetime(known_late_orders["order_delivered_customer_date"].dt.date)
        - pd.to_datetime(known_late_orders["order_estimated_delivery_date"].dt.date)
    ).dt.days
    avg_delay_days = float(delay_days.mean())

    # KPI-17, KPI-17b, KPI-17c: Latest review score & On-Time vs Late (D-06, D-16)
    latest_reviews = reviews.loc[reviews["is_latest_order_review"]].copy()
    avg_review_score = float(latest_reviews["review_score"].mean())

    reviews_with_timeliness = latest_reviews.merge(
        known_late_orders[["order_id", "is_late_known", "is_late"]],
        on="order_id",
        how="inner",
    )
    ontime_reviews = reviews_with_timeliness.loc[
        reviews_with_timeliness["is_late_known"] & (~reviews_with_timeliness["is_late"])
    ]
    late_reviews = reviews_with_timeliness.loc[
        reviews_with_timeliness["is_late_known"] & reviews_with_timeliness["is_late"]
    ]
    ontime_mean = ontime_reviews["review_score"].mean()
    late_mean = late_reviews["review_score"].mean()
    ontime_review_score = round(float(ontime_mean), 6) if pd.notna(ontime_mean) else float("nan")
    late_review_score = round(float(late_mean), 6) if pd.notna(late_mean) else float("nan")

    return {
        "total_revenue": total_revenue,
        "gmv": gmv,
        "delivered_revenue": delivered_revenue,
        "total_orders": total_orders,
        "unique_customers": unique_customers,
        "average_order_value": average_order_value,
        "repeat_customer_rate": round(repeat_customer_rate, 6),
        "avg_delivery_days": round(avg_delivery_days, 6),
        "late_delivery_rate": round(late_delivery_rate, 6),
        "avg_delay_days": round(avg_delay_days, 6),
        "avg_review_score": round(avg_review_score, 6),
        "ontime_review_score": ontime_review_score,
        "late_review_score": late_review_score,
    }
