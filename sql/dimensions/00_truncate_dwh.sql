-- Purpose: Truncate dwh fact and dimension tables cleanly for idempotent full reload (no DROP).

TRUNCATE TABLE
    dwh.fact_order_items,
    dwh.fact_orders,
    dwh.fact_payments,
    dwh.fact_reviews,
    dwh.dim_customer,
    dwh.dim_product,
    dwh.dim_seller,
    dwh.dim_geography,
    dwh.dim_date
RESTART IDENTITY;
