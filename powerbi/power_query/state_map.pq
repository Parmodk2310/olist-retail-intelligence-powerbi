// Query name in Power BI: State Map
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_v_state_map = Source{[Schema = "dwh", Item = "v_state_map"]}[Data],
    Selected = Table.SelectColumns(
        dwh_v_state_map,
        {"state_code", "state_name", "centroid_lat", "centroid_lon"}
    ),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"state_code", type text},
            {"state_name", type text},
            {"centroid_lat", type number},
            {"centroid_lon", type number}
        }
    )
in
    Typed
