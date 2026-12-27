"""Integration tests reconciling Python analytics KPIs and cohort matrix against SQL."""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics.cohorts import compute_cohort_retention
from src.analytics.python_kpis import compute_headline_kpis
from src.cleaning.cleaner import load_processed_tables
from src.config import get_settings


@pytest.mark.requires_full_data
def test_python_headline_kpis_reconcile_with_sql_expected_kpis() -> None:
    """Python revenue, orders, customers, AOV, repeat, late, and review match SQL."""
    settings = get_settings()
    processed = load_processed_tables(settings.processed_dir)
    py_kpis = compute_headline_kpis(processed)

    expected_path = settings.project_root / "powerbi" / "expected_kpis.csv"
    expected_df = pd.read_csv(expected_path)
    all_ctx = expected_df.loc[expected_df["filter_context"] == "all"].set_index("kpi_id")[
        "sql_value"
    ]

    assert py_kpis["total_revenue"] == pytest.approx(float(all_ctx["KPI-01"]), abs=0.01)
    assert py_kpis["gmv"] == pytest.approx(float(all_ctx["KPI-02"]), abs=0.01)
    assert py_kpis["delivered_revenue"] == pytest.approx(float(all_ctx["KPI-03"]), abs=0.01)
    assert py_kpis["total_orders"] == int(float(all_ctx["KPI-04"]))
    assert py_kpis["average_order_value"] == pytest.approx(float(all_ctx["KPI-05"]), abs=0.01)
    assert py_kpis["unique_customers"] == int(float(all_ctx["KPI-06"]))
    assert py_kpis["repeat_customer_rate"] == pytest.approx(float(all_ctx["KPI-13"]), abs=1e-6)
    assert py_kpis["avg_delivery_days"] == pytest.approx(float(all_ctx["KPI-14"]), abs=1e-6)
    assert py_kpis["late_delivery_rate"] == pytest.approx(float(all_ctx["KPI-15"]), abs=1e-6)
    assert py_kpis["avg_delay_days"] == pytest.approx(float(all_ctx["KPI-16"]), abs=1e-6)
    assert py_kpis["avg_review_score"] == pytest.approx(float(all_ctx["KPI-17"]), abs=1e-6)
    assert py_kpis["ontime_review_score"] == pytest.approx(float(all_ctx["KPI-17b"]), abs=1e-6)
    assert py_kpis["late_review_score"] == pytest.approx(float(all_ctx["KPI-17c"]), abs=1e-6)


@pytest.mark.requires_full_data
def test_python_cohort_retention_matches_sql_matrix_exactly() -> None:
    """Python cohort retention matrix equals SQL `05_cohort_retention_matrix.csv` exactly."""
    settings = get_settings()
    processed = load_processed_tables(settings.processed_dir)
    py_cohort = compute_cohort_retention(processed["orders"], processed["customers"])

    sql_cohort_path = settings.sql_dir / "kpis" / "results" / "05_cohort_retention_matrix.csv"
    sql_cohort = pd.read_csv(sql_cohort_path)

    py_sorted = py_cohort.sort_values(["cohort_month", "month_offset"]).reset_index(drop=True)
    sql_sorted = sql_cohort.sort_values(["cohort_month", "month_offset"]).reset_index(drop=True)

    assert len(py_sorted) == len(sql_sorted)
    assert py_sorted["cohort_month"].tolist() == sql_sorted["cohort_month"].tolist()
    assert py_sorted["month_offset"].tolist() == sql_sorted["month_offset"].tolist()
    assert py_sorted["cohort_size"].tolist() == sql_sorted["cohort_size"].tolist()
    assert py_sorted["active_customers"].tolist() == sql_sorted["active_customers"].tolist()
    pd.testing.assert_series_equal(
        py_sorted["retention_rate"].astype(float),
        sql_sorted["retention_rate"].astype(float),
        atol=1e-6,
        check_names=False,
    )
