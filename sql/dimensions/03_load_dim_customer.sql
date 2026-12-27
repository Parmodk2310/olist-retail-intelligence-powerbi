-- Purpose: Populate dwh.dim_customer at customer_unique_id grain (D-03).
-- Uses the most recent order's geography per customer_unique_id deterministically.

WITH ranked_customer_orders AS (
    SELECT
        c.customer_unique_id,
        c.customer_zip_code_prefix,
        c.customer_city_normalized,
        c.customer_state,
        ROW_NUMBER() OVER (
            PARTITION BY c.customer_unique_id
            ORDER BY o.order_purchase_timestamp DESC NULLS LAST, c.customer_id ASC
        ) AS rn
    FROM stg.customers AS c
    LEFT JOIN stg.orders AS o
      ON o.customer_id = c.customer_id
)
INSERT INTO dwh.dim_customer (
    customer_unique_id,
    customer_zip_code_prefix,
    customer_city,
    customer_state,
    customer_geography_key
)
SELECT
    r.customer_unique_id,
    r.customer_zip_code_prefix,
    r.customer_city_normalized,
    r.customer_state,
    g.geography_key
FROM ranked_customer_orders AS r
JOIN dwh.dim_geography AS g
  ON g.zip_code_prefix = r.customer_zip_code_prefix
WHERE r.rn = 1
ORDER BY r.customer_unique_id;
