// Query name in Power BI: Dim Customer
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_dim_customer = Source{[Schema = "dwh", Item = "dim_customer"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_dim_customer,
        {
            {"customer_key", Int64.Type},
            {"customer_unique_id", type text},
            {"customer_zip_code_prefix", type text},
            {"customer_city", type text},
            {"customer_state", type text},
            {"customer_geography_key", Int64.Type}
        }
    )
in
    Typed
