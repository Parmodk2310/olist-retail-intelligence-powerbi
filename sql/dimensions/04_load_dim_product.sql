-- Purpose: Populate dwh.dim_product at product_id grain with explicit 'uncategorized' mapping.

INSERT INTO dwh.dim_product (
    product_id,
    product_category_name,
    category_english,
    is_category_missing,
    is_category_untranslated,
    product_name_length,
    product_description_length,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    has_missing_dimensions,
    has_nonpositive_dimensions
)
SELECT
    product_id,
    product_category_name,
    product_category_name_english AS category_english,
    is_category_missing,
    is_category_untranslated,
    product_name_length,
    product_description_length,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    has_missing_dimensions,
    has_nonpositive_dimensions
FROM stg.products
ORDER BY product_id;
