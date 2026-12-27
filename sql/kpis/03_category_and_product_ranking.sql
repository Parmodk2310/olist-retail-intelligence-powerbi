-- Purpose: Category revenue contribution and Top-N product/seller concentration (KPI #18, #19).
-- Grain: Category summary rows with ROW_NUMBER, RANK, DENSE_RANK, and Pareto cumulative share.
-- KPI ID: KPI-18, KPI-19.

WITH category_rev AS (
    SELECT
        dp.category_english,
        COUNT(DISTINCT fi.order_id)::BIGINT AS orders,
        COUNT(*)::BIGINT AS items,
        SUM(fi.price)::NUMERIC(14, 2) AS revenue,
        SUM(fi.price + fi.freight_value)::NUMERIC(14, 2) AS gmv
    FROM dwh.fact_order_items AS fi
    JOIN dwh.dim_product AS dp
      ON dp.product_key = fi.product_key
    WHERE fi.is_revenue_order
    GROUP BY dp.category_english
),
product_top10 AS (
    SELECT
        SUM(revenue)::NUMERIC(14, 2) AS top10_product_revenue
    FROM (
        SELECT
            dp.product_id,
            SUM(fi.price) AS revenue,
            ROW_NUMBER() OVER (ORDER BY SUM(fi.price) DESC, dp.product_id ASC) AS rn
        FROM dwh.fact_order_items AS fi
        JOIN dwh.dim_product AS dp
          ON dp.product_key = fi.product_key
        WHERE fi.is_revenue_order
        GROUP BY dp.product_id
    ) AS p
    WHERE rn <= 10
),
seller_top10 AS (
    SELECT
        SUM(revenue)::NUMERIC(14, 2) AS top10_seller_revenue
    FROM (
        SELECT
            ds.seller_id,
            SUM(fi.price) AS revenue,
            ROW_NUMBER() OVER (ORDER BY SUM(fi.price) DESC, ds.seller_id ASC) AS rn
        FROM dwh.fact_order_items AS fi
        JOIN dwh.dim_seller AS ds
          ON ds.seller_key = fi.seller_key
        WHERE fi.is_revenue_order
        GROUP BY ds.seller_id
    ) AS s
    WHERE rn <= 10
),
totals AS (
    SELECT SUM(revenue)::NUMERIC(14, 2) AS total_revenue FROM category_rev
)
SELECT
    ROW_NUMBER() OVER (ORDER BY c.revenue DESC, c.category_english ASC) AS row_num,
    RANK() OVER (ORDER BY c.revenue DESC) AS rev_rank,
    DENSE_RANK() OVER (ORDER BY c.revenue DESC) AS rev_dense_rank,
    c.category_english,
    c.orders,
    c.items,
    c.revenue,
    c.gmv,
    ROUND(c.revenue / t.total_revenue, 6) AS category_revenue_share,
    ROUND(
        SUM(c.revenue) OVER (ORDER BY c.revenue DESC, c.category_english ASC) / t.total_revenue,
        6
    ) AS cumulative_revenue_share,
    ROUND(pt.top10_product_revenue / t.total_revenue, 6) AS top10_products_share_overall,
    ROUND(st.top10_seller_revenue / t.total_revenue, 6) AS top10_sellers_share_overall
FROM category_rev AS c
CROSS JOIN totals AS t
CROSS JOIN product_top10 AS pt
CROSS JOIN seller_top10 AS st
ORDER BY c.revenue DESC, c.category_english ASC;
