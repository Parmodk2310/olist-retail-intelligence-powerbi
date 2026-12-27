-- Purpose: Create Power BI / Python analytics output tables in dwh (P3 RFM and P7 Forecast).

-- GRAIN: One row per valid unique customer (customer_unique_id).
CREATE TABLE IF NOT EXISTS dwh.customer_rfm (
    customer_unique_id TEXT PRIMARY KEY,
    recency_days INTEGER NOT NULL,
    frequency_orders INTEGER NOT NULL,
    frequency_band TEXT NOT NULL,
    monetary_revenue NUMERIC(14, 2) NOT NULL,
    r_score SMALLINT NOT NULL,
    f_score SMALLINT NOT NULL,
    m_score SMALLINT NOT NULL,
    rfm_segment TEXT NOT NULL,
    reference_date DATE NOT NULL
);

-- GRAIN: One row per (year_month, model_name, series_type).
CREATE TABLE IF NOT EXISTS dwh.forecast_monthly (
    year_month CHAR(7) NOT NULL,
    model_name TEXT NOT NULL,
    series_type TEXT NOT NULL,
    actual_revenue NUMERIC(14, 2),
    point_forecast NUMERIC(14, 2),
    lower_80 NUMERIC(14, 2),
    upper_80 NUMERIC(14, 2),
    lower_95 NUMERIC(14, 2),
    upper_95 NUMERIC(14, 2),
    backtest_wape DOUBLE PRECISION,
    is_best_model BOOLEAN NOT NULL,
    PRIMARY KEY (year_month, model_name, series_type)
);
