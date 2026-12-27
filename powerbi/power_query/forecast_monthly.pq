// Query name in Power BI: Forecast Monthly
// Paste everything below into Home > New Source > Blank Query > Advanced Editor
// Requires parameters PgServer and PgDatabase
let
    Source = PostgreSQL.Database(PgServer, PgDatabase),
    dwh_forecast_monthly = Source{[Schema = "dwh", Item = "forecast_monthly"]}[Data],
    Typed = Table.TransformColumnTypes(
        dwh_forecast_monthly,
        {
            {"year_month", type text},
            {"model_name", type text},
            {"series_type", type text},
            {"actual_revenue", Currency.Type},
            {"point_forecast", Currency.Type},
            {"lower_80", Currency.Type},
            {"upper_80", Currency.Type},
            {"lower_95", Currency.Type},
            {"upper_95", Currency.Type},
            {"backtest_wape", type number},
            {"is_best_model", type logical}
        }
    )
in
    Typed
