// Query name in Power BI: Dim Product
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_dim_product = Source{[Schema = "dwh", Item = "dim_product"]}[Data],
    Selected = Table.SelectColumns(
        dwh_dim_product,
        {
            "product_key",
            "product_id",
            "product_category_name",
            "category_english",
            "is_category_missing",
            "is_category_untranslated",
            "product_photos_qty"
        }
    ),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"product_key", Int64.Type},
            {"product_id", type text},
            {"product_category_name", type text},
            {"category_english", type text},
            {"is_category_missing", type logical},
            {"is_category_untranslated", type logical},
            {"product_photos_qty", Int64.Type}
        }
    )
in
    Typed
