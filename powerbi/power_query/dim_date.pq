// Query name in Power BI: Dim Date
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_dim_date = Source{[Schema = "dwh", Item = "dim_date"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_dim_date,
        {
            {"date_key", Int64.Type},
            {"date", type date},
            {"year", Int64.Type},
            {"quarter", Int64.Type},
            {"month", Int64.Type},
            {"month_name", type text},
            {"year_month", type text},
            {"day_of_month", Int64.Type},
            {"day_of_week", Int64.Type},
            {"day_name", type text},
            {"is_weekend", type logical},
            {"is_analysis_window", type logical},
            {"is_dense_month", type logical}
        }
    )
in
    Typed
