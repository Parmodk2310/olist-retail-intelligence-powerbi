-- Purpose: Populate dwh.dim_geography at zip_code_prefix grain (D-07).
-- Takes median lat/lng (excluding out-of-Brazil points) and mode city/state per zip prefix,
-- plus fallback entries from customers/sellers for prefixes absent in geolocation (DQ15).

WITH geo_coords AS (
    SELECT
        geolocation_zip_code_prefix AS zip_code_prefix,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY geolocation_lat)
            FILTER (WHERE NOT is_out_of_brazil_bounds) AS latitude,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY geolocation_lng)
            FILTER (WHERE NOT is_out_of_brazil_bounds) AS longitude
    FROM stg.geolocation
    GROUP BY geolocation_zip_code_prefix
),
geo_city_state_counts AS (
    SELECT
        geolocation_zip_code_prefix AS zip_code_prefix,
        geolocation_city_normalized AS city,
        geolocation_state AS state,
        COUNT(*) AS row_cnt
    FROM stg.geolocation
    GROUP BY geolocation_zip_code_prefix, geolocation_city_normalized, geolocation_state
),
geo_top_city_state AS (
    SELECT
        zip_code_prefix,
        city,
        state,
        ROW_NUMBER() OVER (
            PARTITION BY zip_code_prefix
            ORDER BY row_cnt DESC, city ASC, state ASC
        ) AS rn
    FROM geo_city_state_counts
),
geo_zips AS (
    SELECT
        t.zip_code_prefix,
        t.city,
        t.state,
        c.latitude,
        c.longitude,
        (c.latitude IS NOT NULL AND c.longitude IS NOT NULL) AS has_geo_coords
    FROM geo_top_city_state AS t
    JOIN geo_coords AS c
      ON c.zip_code_prefix = t.zip_code_prefix
    WHERE t.rn = 1
),
party_zips_raw AS (
    SELECT
        customer_zip_code_prefix AS zip_code_prefix,
        customer_city_normalized AS city,
        customer_state AS state
    FROM stg.customers
    UNION ALL
    SELECT
        seller_zip_code_prefix AS zip_code_prefix,
        seller_city_normalized AS city,
        seller_state AS state
    FROM stg.sellers
),
missing_zips_counts AS (
    SELECT
        p.zip_code_prefix,
        p.city,
        p.state,
        COUNT(*) AS row_cnt
    FROM party_zips_raw AS p
    LEFT JOIN geo_zips AS g
      ON g.zip_code_prefix = p.zip_code_prefix
    WHERE g.zip_code_prefix IS NULL
    GROUP BY p.zip_code_prefix, p.city, p.state
),
missing_zips_top AS (
    SELECT
        zip_code_prefix,
        city,
        state,
        ROW_NUMBER() OVER (
            PARTITION BY zip_code_prefix
            ORDER BY row_cnt DESC, city ASC, state ASC
        ) AS rn
    FROM missing_zips_counts
)
INSERT INTO dwh.dim_geography (
    zip_code_prefix,
    city,
    state,
    latitude,
    longitude,
    has_geo_coords
)
SELECT
    zip_code_prefix,
    city,
    state,
    latitude,
    longitude,
    has_geo_coords
FROM geo_zips
UNION ALL
SELECT
    zip_code_prefix,
    city,
    state,
    NULL::DOUBLE PRECISION AS latitude,
    NULL::DOUBLE PRECISION AS longitude,
    FALSE AS has_geo_coords
FROM missing_zips_top
WHERE rn = 1
ORDER BY zip_code_prefix;
