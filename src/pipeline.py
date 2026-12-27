"""CLI entry point for the retail analytics data pipeline."""

from __future__ import annotations

import argparse
import logging
import sys

from src.analytics.m6_runner import run_python_analytics
from src.analytics.sql_runner import run_sql_analytics
from src.cleaning.cleaner import (
    clean_all_tables,
    cleaning_log_to_dataframe,
    save_processed_tables,
)
from src.config import get_settings
from src.ingestion.load_postgres import run_warehouse_load
from src.ingestion.raw_loader import (
    load_all_raw_tables,
    load_interim_tables,
    parse_raw_to_interim,
    save_interim_tables,
    verify_raw_files,
    write_raw_manifest,
)
from src.logging_setup import configure_logging, log_event
from src.validation.quality_report import generate_data_quality_report
from src.validation.schemas import SchemaValidationError, validate_processed_tables


def run_ingest_stage() -> None:
    """Execute Milestone M2: verify raw CSVs, write manifest, load interim, profile DQ01-DQ20."""
    settings = get_settings()
    logger = configure_logging(level=settings.log_level)
    log_event(logger, logging.INFO, "pipeline_stage_start", stage="ingest")

    raw_paths = verify_raw_files(settings.raw_dir)
    write_raw_manifest(settings.raw_dir)
    raw_tables = load_all_raw_tables(settings.raw_dir)
    interim_tables = parse_raw_to_interim(raw_tables)
    save_interim_tables(interim_tables, settings.interim_dir)
    generate_data_quality_report(
        raw_tables=raw_tables,
        interim_tables=interim_tables,
        output_path=settings.docs_dir / "data_quality_report.md",
        raw_paths=raw_paths,
    )
    log_event(logger, logging.INFO, "pipeline_stage_complete", stage="ingest")


def run_clean_stage() -> None:
    """Execute Milestone M3: clean interim tables, validate with Pandera, save processed CSVs."""
    settings = get_settings()
    logger = configure_logging(level=settings.log_level)
    log_event(logger, logging.INFO, "pipeline_stage_start", stage="clean")

    interim_tables = load_interim_tables(settings.interim_dir)
    processed_tables, rules = clean_all_tables(interim_tables)
    cleaning_log = cleaning_log_to_dataframe(rules)
    validated = validate_processed_tables(processed_tables, cleaning_log=cleaning_log)
    save_processed_tables(validated, cleaning_log, settings.processed_dir)
    log_event(logger, logging.INFO, "pipeline_stage_complete", stage="clean")


def run_warehouse_stage() -> None:
    """Execute Milestone M4: load processed CSVs to `stg` and build `dwh` star schema."""
    settings = get_settings()
    logger = configure_logging(level=settings.log_level)
    log_event(logger, logging.INFO, "pipeline_stage_start", stage="warehouse")

    summary = run_warehouse_load(settings=settings, create_db=True)
    log_event(
        logger,
        logging.INFO,
        "pipeline_stage_complete",
        stage="warehouse",
        fact_orders=summary.dwh_counts["fact_orders"],
        fact_order_items=summary.dwh_counts["fact_order_items"],
        valid_revenue=round(summary.valid_revenue_base, 2),
    )


def run_sql_stage() -> None:
    """Execute Milestone M5: apply SQL views, run SQL tests, and export KPI CSVs."""
    settings = get_settings()
    logger = configure_logging(level=settings.log_level)
    log_event(logger, logging.INFO, "pipeline_stage_start", stage="sql")

    summary = run_sql_analytics(settings=settings)
    log_event(
        logger,
        logging.INFO,
        "pipeline_stage_complete",
        stage="sql",
        tests_passed=len(summary.tests_passed),
        expected_kpis_rows=summary.expected_kpis_rows,
    )


def run_analytics_stage() -> None:
    """Execute Milestone M6: RFM, cohorts, delivery delays, forecasting, scenarios, figures."""
    settings = get_settings()
    logger = configure_logging(level=settings.log_level)
    log_event(logger, logging.INFO, "pipeline_stage_start", stage="analytics")

    summary = run_python_analytics(settings=settings, write_to_postgres=True)
    log_event(
        logger,
        logging.INFO,
        "pipeline_stage_complete",
        stage="analytics",
        rfm_rows=summary.rfm_rows,
        cohort_rows=summary.cohort_rows,
        forecast_rows=summary.forecast_rows,
        db_loaded=summary.db_loaded,
    )


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Olist Retail Intelligence & Revenue Analytics pipeline runner."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_cmd = subparsers.add_parser("run", help="Run pipeline stages.")
    run_cmd.add_argument(
        "--stage",
        choices=["ingest", "clean", "warehouse", "sql", "analytics", "all"],
        default="ingest",
        help="Pipeline stage to run.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    logger = configure_logging(level=get_settings().log_level)

    try:
        if args.command == "run":
            if args.stage == "ingest":
                run_ingest_stage()
            elif args.stage == "clean":
                run_clean_stage()
            elif args.stage == "warehouse":
                run_warehouse_stage()
            elif args.stage == "sql":
                run_sql_stage()
            elif args.stage == "analytics":
                run_analytics_stage()
            elif args.stage == "all":
                run_ingest_stage()
                run_clean_stage()
                run_warehouse_stage()
                run_sql_stage()
                run_analytics_stage()
    except FileNotFoundError as exc:
        log_event(logger, logging.ERROR, "input_files_missing", error=str(exc))
        return 1
    except SchemaValidationError as exc:
        log_event(logger, logging.ERROR, "validation_failed", error=str(exc))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
