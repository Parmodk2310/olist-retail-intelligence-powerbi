// Query name in Power BI: Customer RFM
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_customer_rfm = Source{[Schema = "dwh", Item = "customer_rfm"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_customer_rfm,
        {
            {"customer_unique_id", type text},
            {"recency_days", Int64.Type},
            {"frequency_orders", Int64.Type},
            {"frequency_band", type text},
            {"monetary_revenue", Currency.Type},
            {"r_score", Int64.Type},
            {"f_score", Int64.Type},
            {"m_score", Int64.Type},
            {"rfm_segment", type text},
            {"reference_date", type date}
        }
    )
in
    Typed
