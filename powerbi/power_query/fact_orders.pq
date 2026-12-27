// Query name in Power BI: Fact Orders
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_fact_orders = Source{[Schema = "dwh", Item = "fact_orders"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_fact_orders,
        {
            {"order_id", type text},
            {"customer_key", Int64.Type},
            {"purchase_date_key", Int64.Type},
            {"customer_geography_key", Int64.Type},
            {"order_status", type text},
            {"order_purchase_timestamp", type datetime},
            {"order_approved_at", type datetime},
            {"order_delivered_carrier_date", type datetime},
            {"order_delivered_customer_date", type datetime},
            {"order_estimated_delivery_date", type datetime},
            {"delivery_days", type number},
            {"delay_days", Int64.Type},
            {"is_revenue_order", type logical},
            {"is_delivered", type logical},
            {"is_late_known", type logical},
            {"is_late", type logical},
            {"has_date_anomaly", type logical},
            {"item_count", Int64.Type},
            {"order_price_total", Currency.Type},
            {"order_freight_total", Currency.Type},
            {"payment_total", Currency.Type}
        }
    )
in
    Typed
