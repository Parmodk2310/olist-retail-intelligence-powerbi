-- Purpose: Create indexes on FK columns, date keys, and analytical filter attributes.

CREATE INDEX IF NOT EXISTS idx_dim_date_year_month ON dwh.dim_date (year_month);
CREATE INDEX IF NOT EXISTS idx_dim_customer_geo_key ON dwh.dim_customer (customer_geography_key);
CREATE INDEX IF NOT EXISTS idx_dim_seller_geo_key ON dwh.dim_seller (seller_geography_key);
CREATE INDEX IF NOT EXISTS idx_dim_product_category_en ON dwh.dim_product (category_english);

CREATE INDEX IF NOT EXISTS idx_fact_order_items_customer_key ON dwh.fact_order_items (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_items_product_key ON dwh.fact_order_items (product_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_items_seller_key ON dwh.fact_order_items (seller_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_items_purchase_date_key ON dwh.fact_order_items (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_items_cust_geo_key ON dwh.fact_order_items (customer_geography_key);
CREATE INDEX IF NOT EXISTS idx_fact_order_items_seller_geo_key ON dwh.fact_order_items (seller_geography_key);

CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_key ON dwh.fact_orders (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_orders_purchase_date_key ON dwh.fact_orders (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_orders_cust_geo_key ON dwh.fact_orders (customer_geography_key);
CREATE INDEX IF NOT EXISTS idx_fact_orders_status ON dwh.fact_orders (order_status);
CREATE INDEX IF NOT EXISTS idx_fact_orders_is_late_known ON dwh.fact_orders (is_late_known);

CREATE INDEX IF NOT EXISTS idx_fact_payments_customer_key ON dwh.fact_payments (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_payments_purchase_date_key ON dwh.fact_payments (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_payments_order_id ON dwh.fact_payments (order_id);

CREATE INDEX IF NOT EXISTS idx_fact_reviews_customer_key ON dwh.fact_reviews (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_purchase_date_key ON dwh.fact_reviews (purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_creation_date_key ON dwh.fact_reviews (creation_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_order_id ON dwh.fact_reviews (order_id);
CREATE INDEX IF NOT EXISTS idx_fact_reviews_is_late_known ON dwh.fact_reviews (is_late_known);
