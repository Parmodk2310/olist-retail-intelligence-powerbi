// Query name in Power BI: Fact Payments
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_fact_payments = Source{[Schema = "dwh", Item = "fact_payments"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_fact_payments,
        {
            {"order_id", type text},
            {"payment_sequential", Int64.Type},
            {"customer_key", Int64.Type},
            {"purchase_date_key", Int64.Type},
            {"payment_type", type text},
            {"payment_installments", Int64.Type},
            {"payment_value", Currency.Type},
            {"is_revenue_order", type logical}
        }
    )
in
    Typed
