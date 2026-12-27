// Query name in Power BI: Dim Geography
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_dim_geography = Source{[Schema = "dwh", Item = "dim_geography"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_dim_geography,
        {
            {"geography_key", Int64.Type},
            {"zip_code_prefix", type text},
            {"city", type text},
            {"state", type text},
            {"latitude", type number},
            {"longitude", type number},
            {"has_geo_coords", type logical}
        }
    )
in
    Typed
