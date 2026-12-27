-- Purpose: Populate dwh.dim_seller at seller_id grain.

INSERT INTO dwh.dim_seller (
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state,
    seller_geography_key
)
SELECT
    s.seller_id,
    s.seller_zip_code_prefix,
    s.seller_city_normalized AS seller_city,
    s.seller_state,
    g.geography_key
FROM stg.sellers AS s
JOIN dwh.dim_geography AS g
  ON g.zip_code_prefix = s.seller_zip_code_prefix
ORDER BY s.seller_id;
