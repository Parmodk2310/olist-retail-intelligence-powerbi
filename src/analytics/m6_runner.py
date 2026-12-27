"""Orchestrate Milestone M6 Python analytics, figures, and PostgreSQL exports."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from psycopg2 import sql

from src.analytics.cohorts import compute_cohort_retention, plot_cohort_heatmap
from src.analytics.delivery import analyze_delivery_delays, plot_delivery_figures
from src.analytics.forecasting import (
    plot_forecast,
    prepare_dense_monthly_revenue,
    run_forecasting,
    run_rolling_origin_backtest,
)
from src.analytics.python_kpis import compute_headline_kpis
from src.analytics.rfm import compute_rfm, plot_rfm_segments
from src.analytics.scenarios import build_simulated_scenarios
from src.cleaning.cleaner import load_processed_tables
from src.config import Settings, get_settings
from src.ingestion.load_postgres import _connect
from src.logging_setup import log_event

LOGGER = logging.getLogger("retail_analytics.m6")


@dataclass(frozen=True)
class PythonAnalyticsSummary:
    """Summary of M6 outputs, figures, and PostgreSQL table row counts."""

    headline_kpis: dict[str, float | int]
    rfm_rows: int
    cohort_rows: int
    forecast_rows: int
    backtest_rows: int
    scenario_rows: int
    figures: list[Path]
    db_loaded: bool


def _write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")
    return path


def _copy_df_to_dwh_table(cursor: Any, table_name: str, csv_path: Path) -> int:
    """Truncate `dwh.<table_name>` and COPY CSV rows cleanly."""
    cursor.execute(sql.SQL("TRUNCATE TABLE dwh.{};").format(sql.Identifier(table_name)))
    stmt = sql.SQL("COPY dwh.{} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '');").format(
        sql.Identifier(table_name)
    )
    with csv_path.open("r", encoding="utf-8") as handle:
        cursor.copy_expert(stmt.as_string(cursor), handle)
    cursor.execute(sql.SQL("SELECT COUNT(*) FROM dwh.{};").format(sql.Identifier(table_name)))
    return int(cursor.fetchone()[0])


def run_python_analytics(
    settings: Settings | None = None,
    *,
    write_to_postgres: bool = True,
) -> PythonAnalyticsSummary:
    """Execute M6 analytics on `data/processed/`, generate figures, and load P3/P7 DWH tables."""
    cfg = settings if settings is not None else get_settings()
    processed = load_processed_tables(cfg.processed_dir)
    out_dir = cfg.processed_dir
    fig_dir = cfg.figures_dir

    headline = compute_headline_kpis(processed)
    log_event(
        LOGGER,
        logging.INFO,
        "python_kpis_computed",
        total_revenue=headline["total_revenue"],
        total_orders=headline["total_orders"],
    )

    # 1. RFM
    rfm_df, rfm_summary = compute_rfm(
        processed["orders"], processed["order_items"], processed["customers"]
    )
    rfm_csv = _write_csv(rfm_df, out_dir / "customer_rfm.csv")
    _write_csv(rfm_summary, out_dir / "rfm_segment_summary.csv")
    fig_rfm = plot_rfm_segments(rfm_summary, fig_dir / "rfm_segments.png")

    # 2. Cohort retention
    cohort_df = compute_cohort_retention(processed["orders"], processed["customers"])
    _write_csv(cohort_df, out_dir / "cohort_retention.csv")
    fig_cohort = plot_cohort_heatmap(cohort_df, fig_dir / "cohort_retention_heatmap.png")

    # 3. Delivery delay investigation
    delivery = analyze_delivery_delays(
        processed["orders"],
        processed["order_items"],
        processed["products"],
        processed["order_reviews"],
        processed["customers"],
    )
    for name, df in delivery.items():
        _write_csv(df, out_dir / f"delivery_{name}.csv")
    fig_state, fig_rev = plot_delivery_figures(
        delivery,
        fig_dir / "delivery_late_by_state.png",
        fig_dir / "review_score_by_lateness.png",
    )

    # 4. Forecasting (2017-02..2018-08 only, D-09)
    dense_monthly = prepare_dense_monthly_revenue(processed["orders"], processed["order_items"])
    forecast_df, backtest_df = run_forecasting(dense_monthly)
    rolling_bt_df = run_rolling_origin_backtest(dense_monthly)
    forecast_csv = _write_csv(forecast_df, out_dir / "forecast_monthly.csv")
    _write_csv(backtest_df, out_dir / "forecast_backtest.csv")
    _write_csv(rolling_bt_df, out_dir / "forecast_rolling_backtest.csv")
    fig_fc = plot_forecast(forecast_df, fig_dir / "revenue_forecast.png")

    # 5. Simulated scenarios
    scenarios_df = build_simulated_scenarios(
        forecast_df, headline, total_valid_customers=len(rfm_df)
    )
    _write_csv(scenarios_df, out_dir / "scenario_analysis.csv")

    db_loaded = False
    if write_to_postgres:
        ddl_path = cfg.sql_dir / "ddl" / "06_create_dwh_analytics_tables.sql"
        conn = _connect(cfg)
        try:
            with conn, conn.cursor() as cur:
                cur.execute(ddl_path.read_text(encoding="utf-8"))
                db_rfm = _copy_df_to_dwh_table(cur, "customer_rfm", rfm_csv)
                db_fc = _copy_df_to_dwh_table(cur, "forecast_monthly", forecast_csv)
            db_loaded = True
            log_event(
                LOGGER,
                logging.INFO,
                "m6_postgres_loaded",
                customer_rfm_rows=db_rfm,
                forecast_monthly_rows=db_fc,
            )
        finally:
            conn.close()

    figures = [fig_rfm, fig_cohort, fig_state, fig_rev, fig_fc]
    log_event(
        LOGGER,
        logging.INFO,
        "python_analytics_complete",
        rfm_rows=len(rfm_df),
        cohort_rows=len(cohort_df),
        forecast_rows=len(forecast_df),
        figures=len(figures),
        db_loaded=db_loaded,
    )
    return PythonAnalyticsSummary(
        headline_kpis=headline,
        rfm_rows=len(rfm_df),
        cohort_rows=len(cohort_df),
        forecast_rows=len(forecast_df),
        backtest_rows=len(backtest_df),
        scenario_rows=len(scenarios_df),
        figures=figures,
        db_loaded=db_loaded,
    )
