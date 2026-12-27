"""Execute M5 SQL views, SQL tests, KPI queries, and export `powerbi/expected_kpis.csv`."""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import Settings, get_settings
from src.ingestion.load_postgres import _connect, execute_sql_directory
from src.logging_setup import log_event

LOGGER = logging.getLogger("retail_analytics.sql_analytics")


@dataclass(frozen=True)
class SqlAnalyticsSummary:
    """Summary of M5 SQL test execution and KPI exports."""

    views_applied: list[str]
    tests_passed: list[str]
    kpi_result_files: dict[str, int]
    expected_kpis_path: Path
    expected_kpis_rows: int


def _fetch_query_dataframe(cursor: Any, sql_text: str) -> pd.DataFrame:
    """Execute a SQL SELECT and return results as a DataFrame."""
    cursor.execute(sql_text)
    rows = cursor.fetchall()
    columns = [desc[0] for desc in (cursor.description or ())]
    return pd.DataFrame(rows, columns=columns)


def run_sql_tests(cursor: Any, tests_dir: Path) -> list[str]:
    """Run all `sql/tests/*.sql` scripts and fail if any returns > 0 failing rows."""
    if not tests_dir.is_dir():
        raise FileNotFoundError(f"SQL tests directory not found: {tests_dir}")
    test_files = sorted(tests_dir.glob("*.sql"))
    if not test_files:
        raise FileNotFoundError(f"No .sql test files found in {tests_dir}")

    passed: list[str] = []
    failures: list[str] = []
    for path in test_files:
        df = _fetch_query_dataframe(cursor, path.read_text(encoding="utf-8"))
        if len(df) > 0:
            sample = df.head(5).to_dict(orient="records")
            failures.append(f"{path.name}: {len(df)} failing row(s); sample={sample}")
            log_event(LOGGER, logging.ERROR, "sql_test_failed", file=path.name, rows=len(df))
        else:
            passed.append(path.name)
            log_event(LOGGER, logging.INFO, "sql_test_passed", file=path.name, failing_rows=0)

    if failures:
        raise RuntimeError("SQL tests failed: " + " | ".join(failures))
    return passed


def _build_expected_kpis(kpi_frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Return the canonical 22-KPI x 4-context reconciliation table directly from SQL."""
    matrix = kpi_frames["08_expected_kpis_4_contexts"].copy()
    return matrix[["kpi_id", "kpi_name", "filter_context", "sql_value", "unit", "notes"]]


def run_sql_analytics(
    settings: Settings | None = None,
    *,
    results_dir: Path | None = None,
    expected_path: Path | None = None,
) -> SqlAnalyticsSummary:
    """Apply views, execute all SQL tests and KPI queries, and export results/CSV."""
    cfg = settings if settings is not None else get_settings()
    out_results_dir = results_dir if results_dir is not None else (cfg.sql_dir / "kpis" / "results")
    out_results_dir.mkdir(parents=True, exist_ok=True)
    out_expected_path = (
        expected_path
        if expected_path is not None
        else (cfg.project_root / "powerbi" / "expected_kpis.csv")
    )
    out_expected_path.parent.mkdir(parents=True, exist_ok=True)

    conn = _connect(cfg)
    try:
        with conn, conn.cursor() as cur:
            views_applied = execute_sql_directory(cur, cfg.sql_dir / "views")
            tests_passed = run_sql_tests(cur, cfg.sql_dir / "tests")

            kpi_dir = cfg.sql_dir / "kpis"
            kpi_files = sorted(kpi_dir.glob("*.sql"))
            if not kpi_files:
                raise FileNotFoundError(f"No KPI .sql files found in {kpi_dir}")

            kpi_frames: dict[str, pd.DataFrame] = {}
            kpi_result_files: dict[str, int] = {}
            for path in kpi_files:
                df = _fetch_query_dataframe(cur, path.read_text(encoding="utf-8"))
                out_csv = out_results_dir / f"{path.stem}.csv"
                df.to_csv(out_csv, index=False, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
                kpi_frames[path.stem] = df
                kpi_result_files[out_csv.name] = len(df)
                log_event(
                    LOGGER,
                    logging.INFO,
                    "kpi_query_exported",
                    query=path.name,
                    rows=len(df),
                    path=str(out_csv),
                )

        expected_df = _build_expected_kpis(kpi_frames)
        expected_df.to_csv(out_expected_path, index=False, lineterminator="\n")
        log_event(
            LOGGER,
            logging.INFO,
            "expected_kpis_exported",
            rows=len(expected_df),
            path=str(out_expected_path),
        )
        return SqlAnalyticsSummary(
            views_applied=views_applied,
            tests_passed=tests_passed,
            kpi_result_files=kpi_result_files,
            expected_kpis_path=out_expected_path,
            expected_kpis_rows=len(expected_df),
        )
    finally:
        conn.close()


if __name__ == "__main__":
    summary = run_sql_analytics()
    print(
        f"SQL_ANALYTICS_OK views={len(summary.views_applied)} "
        f"tests={len(summary.tests_passed)} kpis={len(summary.kpi_result_files)} "
        f"expected_kpis_rows={summary.expected_kpis_rows}"
    )
