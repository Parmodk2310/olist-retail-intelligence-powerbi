-- Purpose: Assert zero FK orphan keys across all dwh fact-to-dimension joins (returns 0 rows on PASS).
-- Grain: One row per failing relationship.

SELECT relationship, orphan_count
FROM (
    SELECT 'fact_order_items->dim_customer' AS relationship, COUNT(*) AS orphan_count
    FROM dwh.fact_order_items AS f LEFT JOIN dwh.dim_customer AS d ON d.customer_key = f.customer_key
    WHERE d.customer_key IS NULL
    UNION ALL
    SELECT 'fact_order_items->dim_product', COUNT(*)
    FROM dwh.fact_order_items AS f LEFT JOIN dwh.dim_product AS d ON d.product_key = f.product_key
    WHERE d.product_key IS NULL
    UNION ALL
    SELECT 'fact_order_items->dim_seller', COUNT(*)
    FROM dwh.fact_order_items AS f LEFT JOIN dwh.dim_seller AS d ON d.seller_key = f.seller_key
    WHERE d.seller_key IS NULL
    UNION ALL
    SELECT 'fact_order_items->dim_date', COUNT(*)
    FROM dwh.fact_order_items AS f LEFT JOIN dwh.dim_date AS d ON d.date_key = f.purchase_date_key
    WHERE d.date_key IS NULL
    UNION ALL
    SELECT 'fact_order_items->dim_geography(cust)', COUNT(*)
    FROM dwh.fact_order_items AS f LEFT JOIN dwh.dim_geography AS d ON d.geography_key = f.customer_geography_key
    WHERE d.geography_key IS NULL
    UNION ALL
    SELECT 'fact_order_items->dim_geography(seller)', COUNT(*)
    FROM dwh.fact_order_items AS f LEFT JOIN dwh.dim_geography AS d ON d.geography_key = f.seller_geography_key
    WHERE d.geography_key IS NULL
    UNION ALL
    SELECT 'fact_orders->dim_customer', COUNT(*)
    FROM dwh.fact_orders AS f LEFT JOIN dwh.dim_customer AS d ON d.customer_key = f.customer_key
    WHERE d.customer_key IS NULL
    UNION ALL
    SELECT 'fact_payments->dim_customer', COUNT(*)
    FROM dwh.fact_payments AS f LEFT JOIN dwh.dim_customer AS d ON d.customer_key = f.customer_key
    WHERE d.customer_key IS NULL
    UNION ALL
    SELECT 'fact_reviews->dim_customer', COUNT(*)
    FROM dwh.fact_reviews AS f LEFT JOIN dwh.dim_customer AS d ON d.customer_key = f.customer_key
    WHERE d.customer_key IS NULL
    UNION ALL
    SELECT 'fact_reviews->dim_date(purchase)', COUNT(*)
    FROM dwh.fact_reviews AS f LEFT JOIN dwh.dim_date AS d ON d.date_key = f.purchase_date_key
    WHERE d.date_key IS NULL
    UNION ALL
    SELECT 'fact_reviews->dim_date(creation)', COUNT(*)
    FROM dwh.fact_reviews AS f LEFT JOIN dwh.dim_date AS d ON d.date_key = f.creation_date_key
    WHERE d.date_key IS NULL
) AS checks
WHERE orphan_count > 0;
