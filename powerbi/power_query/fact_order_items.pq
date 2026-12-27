// Query name in Power BI: Fact Order Items
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_fact_order_items = Source{[Schema = "dwh", Item = "fact_order_items"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_fact_order_items,
        {
            {"order_id", type text},
            {"order_item_id", Int64.Type},
            {"customer_key", Int64.Type},
            {"product_key", Int64.Type},
            {"seller_key", Int64.Type},
            {"purchase_date_key", Int64.Type},
            {"customer_geography_key", Int64.Type},
            {"seller_geography_key", Int64.Type},
            {"shipping_limit_date", type datetime},
            {"price", Currency.Type},
            {"freight_value", Currency.Type},
            {"is_revenue_order", type logical},
            {"is_delivered", type logical}
        }
    )
in
    Typed
