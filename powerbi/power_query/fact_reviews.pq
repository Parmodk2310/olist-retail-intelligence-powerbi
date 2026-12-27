// Query name in Power BI: Fact Reviews
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_fact_reviews = Source{[Schema = "dwh", Item = "fact_reviews"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_fact_reviews,
        {
            {"review_id", type text},
            {"order_id", type text},
            {"customer_key", Int64.Type},
            {"purchase_date_key", Int64.Type},
            {"creation_date_key", Int64.Type},
            {"review_score", Int64.Type},
            {"has_comment", type logical},
            {"response_hours", type number},
            {"review_creation_date", type datetime},
            {"review_answer_timestamp", type datetime},
            {"is_latest_order_review", type logical},
            {"is_delivered", type logical},
            {"is_late_known", type logical},
            {"is_late", type logical}
        }
    )
in
    Typed
