"""PostgreSQL integration test loading the committed fixture end-to-end."""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd
import pytest

from src.analytics.cohorts import compute_cohort_retention
from src.analytics.python_kpis import compute_headline_kpis
from src.analytics.sql_runner import run_sql_analytics
from src.cleaning.cleaner import (
    clean_all_tables,
    cleaning_log_to_dataframe,
    load_processed_tables,
    save_processed_tables,
)
from src.config import PROJECT_ROOT, Settings
from src.ingestion.load_postgres import run_warehouse_load
from src.ingestion.raw_loader import load_all_raw_tables, parse_raw_to_interim, save_interim_tables
from src.validation.schemas import validate_processed_tables

FIXTURE_RAW_DIR = PROJECT_ROOT / "tests" / "fixtures" / "olist_sample"


@pytest.mark.postgres
def test_end_to_end_postgres_fixture_reconciles_sql_python_and_hand_kpis(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Load committed fixture into PostgreSQL, run SQL tests, and reconcile Python=SQL=hand KPIs."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for csv_path in FIXTURE_RAW_DIR.glob("*.csv"):
        shutil.copy2(csv_path, raw_dir / csv_path.name)

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DOCS_DIR", str(tmp_path / "docs"))
    # Never overwrite the real warehouse database `olist_retail` during fixture tests
    monkeypatch.setenv("PGDATABASE", "olist_test")
    settings = Settings()

    raw_tables = load_all_raw_tables(settings.raw_dir)
    interim_tables = parse_raw_to_interim(raw_tables)
    save_interim_tables(interim_tables, settings.interim_dir)

    cleaned, rules = clean_all_tables(interim_tables)
    log_df = cleaning_log_to_dataframe(rules)
    validated = validate_processed_tables(cleaned, cleaning_log=log_df)
    save_processed_tables(validated, log_df, settings.processed_dir)

    # Load into PostgreSQL target test database (`olist_test`)
    wh_summary = run_warehouse_load(settings=settings, create_db=True)
    assert wh_summary.dwh_counts["fact_orders"] == 3
    assert wh_summary.dwh_counts["fact_order_items"] == 4
    assert wh_summary.dwh_counts["fact_reviews"] == 3
    assert wh_summary.valid_revenue_base == pytest.approx(350.00, abs=0.01)

    sql_summary = run_sql_analytics(
        settings=settings,
        results_dir=tmp_path / "sql_results",
        expected_path=tmp_path / "expected_kpis.csv",
    )
    assert len(sql_summary.tests_passed) == 6
    assert sql_summary.expected_kpis_rows > 0

    expected_df = pd.read_csv(tmp_path / "expected_kpis.csv")
    all_ctx = expected_df.loc[expected_df["filter_context"] == "all"].set_index("kpi_id")[
        "sql_value"
    ]

    # Compare SQL against hand-computed fixture answers (tests/fixtures/olist_sample/README.md)
    assert float(all_ctx["KPI-01"]) == pytest.approx(350.00, abs=0.01)
    assert float(all_ctx["KPI-02"]) == pytest.approx(400.00, abs=0.01)
    assert int(float(all_ctx["KPI-04"])) == 2
    assert int(float(all_ctx["KPI-06"])) == 1
    assert float(all_ctx["KPI-05"]) == pytest.approx(175.00, abs=0.01)
    assert float(all_ctx["KPI-13"]) == pytest.approx(1.0, abs=1e-6)
    assert float(all_ctx["KPI-15"]) == pytest.approx(0.5, abs=1e-6)
    assert float(all_ctx["KPI-17"]) == pytest.approx(2.5, abs=1e-6)

    # Compare Python against SQL on the same fixture
    processed = load_processed_tables(settings.processed_dir)
    py_kpis = compute_headline_kpis(processed)
    assert py_kpis["total_revenue"] == pytest.approx(float(all_ctx["KPI-01"]), abs=0.01)
    assert py_kpis["total_orders"] == int(float(all_ctx["KPI-04"]))
    assert py_kpis["unique_customers"] == int(float(all_ctx["KPI-06"]))
    assert py_kpis["repeat_customer_rate"] == pytest.approx(float(all_ctx["KPI-13"]), abs=1e-6)
    assert py_kpis["late_delivery_rate"] == pytest.approx(float(all_ctx["KPI-15"]), abs=1e-6)
    assert py_kpis["avg_review_score"] == pytest.approx(float(all_ctx["KPI-17"]), abs=1e-6)

    py_cohort = compute_cohort_retention(processed["orders"], processed["customers"])
    sql_cohort = pd.read_csv(tmp_path / "sql_results" / "05_cohort_retention_matrix.csv")
    assert len(py_cohort) == len(sql_cohort)
    assert py_cohort["active_customers"].tolist() == sql_cohort["active_customers"].tolist()
