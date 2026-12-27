// Query name in Power BI: Dim Seller
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_dim_seller = Source{[Schema = "dwh", Item = "dim_seller"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_dim_seller,
        {
            {"seller_key", Int64.Type},
            {"seller_id", type text},
            {"seller_zip_code_prefix", type text},
            {"seller_city", type text},
            {"seller_state", type text},
            {"seller_geography_key", Int64.Type}
        }
    )
in
    Typed
