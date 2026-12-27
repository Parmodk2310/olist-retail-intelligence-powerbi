"""Unit tests for M5 SQL KPI definitions, SQL test scripts, and expected KPI export."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.analytics.sql_runner import _build_expected_kpis, run_sql_tests
from src.config import PROJECT_ROOT


def test_m5_sql_headers_and_required_constructs() -> None:
    """KPI queries declare Purpose/Grain/KPI ID headers and cover required SQL constructs."""
    kpi_dir = PROJECT_ROOT / "sql" / "kpis"
    views_dir = PROJECT_ROOT / "sql" / "views"
    kpi_files = sorted(kpi_dir.glob("*.sql"))
    assert len(kpi_files) >= 7

    for path in kpi_files:
        text = path.read_text(encoding="utf-8")
        assert "-- Purpose:" in text, f"Missing Purpose header in {path.name}"
        assert "-- Grain:" in text, f"Missing Grain header in {path.name}"
        assert "-- KPI ID:" in text, f"Missing KPI ID header in {path.name}"

    combined_sql = "\n".join(
        p.read_text(encoding="utf-8").upper()
        for p in [*kpi_files, *sorted(views_dir.glob("*.sql"))]
    )
    for token in (
        "WITH ",
        "LEFT JOIN",
        "ROW_NUMBER()",
        "RANK()",
        "DENSE_RANK()",
        "LAG(",
        "LEAD(",
        "CASE",
        "FILTER (",
        "DATE_TRUNC(",
        "ROWS BETWEEN 2 PRECEDING AND CURRENT ROW",
        "COHORT_MONTH",
    ):
        assert token in combined_sql, f"Expected SQL construct missing: {token}"


def test_m5_sql_tests_exist_and_fail_loudly_on_nonzero_rows(tmp_path: Path) -> None:
    """SQL test runner passes on 0 rows and raises RuntimeError when failing rows appear."""
    test_file = tmp_path / "01_dummy_fail.sql"
    test_file.write_text("SELECT 'bad_row' AS failure;", encoding="utf-8")

    class _FakeCursor:
        description = (("failure",),)

        def execute(self, _sql: str) -> None:
            return None

        def fetchall(self) -> list[tuple[str]]:
            return [("bad_row",)]

    with pytest.raises(RuntimeError, match="SQL tests failed"):
        run_sql_tests(_FakeCursor(), tmp_path)

    sql_tests = sorted((PROJECT_ROOT / "sql" / "tests").glob("*.sql"))
    assert len(sql_tests) >= 5


def test_build_expected_kpis_includes_kpi_01_to_22() -> None:
    """Expected-KPI builder preserves all 22 KPI x 4-context rows from SQL matrix."""
    contexts = ("all", "month_2018_05", "state_SP", "category_health_beauty")
    sample_rows = [
        {
            "kpi_id": f"KPI-{num:02d}",
            "kpi_name": f"Metric {num}",
            "filter_context": ctx,
            "sql_value": "1.0",
            "unit": "BRL",
            "notes": "test",
        }
        for num in range(1, 23)
        for ctx in contexts
    ]
    out = _build_expected_kpis({"08_expected_kpis_4_contexts": pd.DataFrame(sample_rows)})
    assert len(out) == 88
    assert set(out["kpi_id"].unique()) == {f"KPI-{num:02d}" for num in range(1, 23)}
    assert set(out["filter_context"].unique()) == set(contexts)
