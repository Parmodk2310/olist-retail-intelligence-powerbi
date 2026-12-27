-- Purpose: Assert dwh.v_state_map returns 27 clean state rows (on full warehouse) with
-- non-null centroids strictly inside Brazil's mainland bounding box.
-- Grain: Returns 0 rows on PASS; any returned row names an invariant failure.

SELECT invariant_name, detail
FROM (
    SELECT
        'state_map_row_count' AS invariant_name,
        'Expected 27 rows, got ' || COUNT(*)::text AS detail
    FROM dwh.v_state_map
    WHERE (SELECT COUNT(*) FROM dwh.dim_geography) >= 100
    HAVING COUNT(*) <> 27
       AND (SELECT COUNT(*) FROM dwh.dim_geography) >= 100

    UNION ALL

    SELECT
        'state_map_null_or_blank_fields' AS invariant_name,
        'state_code=' || COALESCE(state_code, '<NULL>') AS detail
    FROM dwh.v_state_map
    WHERE state_code IS NULL
       OR state_name IS NULL
       OR TRIM(state_name) = ''
       OR centroid_lat IS NULL
       OR centroid_lon IS NULL

    UNION ALL

    SELECT
        'state_map_outside_brazil_box' AS invariant_name,
        state_code || ' (' || centroid_lat::text || ', ' || centroid_lon::text || ')' AS detail
    FROM dwh.v_state_map
    WHERE centroid_lat < -33.8
       OR centroid_lat > 5.3
       OR centroid_lon < -74.0
       OR centroid_lon > -34.8

    UNION ALL

    SELECT
        'state_map_missing_customer_state' AS invariant_name,
        dc.customer_state AS detail
    FROM (SELECT DISTINCT customer_state FROM dwh.dim_customer) AS dc
    LEFT JOIN dwh.v_state_map AS sm
        ON sm.state_code = dc.customer_state
    WHERE sm.state_code IS NULL
      AND (SELECT COUNT(*) FROM dwh.dim_geography) >= 100
) AS failures;
