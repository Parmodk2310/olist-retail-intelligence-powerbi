"""Unit tests for comparing Power BI DAX results CSV against expected SQL KPIs."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from src.config import PROJECT_ROOT
from src.validation.compare_powerbi_kpis import (
    compare_against_expected,
    main,
    update_kpi_definitions_doc,
)


def _write_synthetic_expected(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "kpi_id,kpi_name,filter_context,sql_value,unit,notes",
                "KPI-01,Total Revenue,all,1000.00,BRL,test",
                "KPI-04,Total Orders,all,10,orders,test",
                "KPI-15,Late Delivery Rate,all,0.067731,ratio,test",
                "KPI-17b,On-Time Review Score,all,4.290386,score_1_to_5,test",
                "KPI-22,Cohort Month-1 Retention,all,0.005000,ratio,no dax measure",
                "KPI-01,Total Revenue,month_2018_05,250.00,BRL,test",
                "KPI-07,Revenue Previous Month,month_2018_05,200.00,BRL,test",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def test_compare_powerbi_kpis_passes_and_updates_doc(tmp_path: Path) -> None:
    """Wide DAX results within documented tolerances pass and update KPI_DEFINITIONS.md."""
    expected_path = tmp_path / "expected_kpis.csv"
    _write_synthetic_expected(expected_path)

    doc_path = tmp_path / "KPI_DEFINITIONS.md"
    shutil.copy2(PROJECT_ROOT / "docs" / "KPI_DEFINITIONS.md", doc_path)

    dax_path = tmp_path / "dax_results.csv"
    dax_path.write_text(
        "\n".join(
            [
                "filter_context,[KPI-01],[KPI-04],[KPI-15],[KPI-17b],[KPI-07]",
                'all,"R$ 1,000.004",10,0.067731,4.2903864,',
                "month_2018_05,250.00,,,,200.004",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    result = compare_against_expected(expected_path, dax_path)
    assert result.evaluated_count == 6
    assert result.passed_count == 6
    assert result.failed_count == 0
    assert result.failures == []

    update_kpi_definitions_doc(doc_path, result)
    # Re-running must be idempotent and preserve footer notes
    update_kpi_definitions_doc(doc_path, result)
    doc_text = doc_path.read_text(encoding="utf-8")
    assert doc_text.count("### Power BI 4-Context Reconciliation Summary") == 1
    assert "Full 4-context export" in doc_text
    assert "`1000.00` BRL | `0.00` | DAX = SQL (within tol)" in doc_text
    assert "`4.290386` | `0.000000` | DAX = SQL (within tol)" in doc_text
    assert "`200.00` BRL | `0.00` | DAX = SQL (within tol)" in doc_text
    assert "Failures: None (all evaluated contexts within tolerance)." in doc_text


def test_compare_powerbi_kpis_flags_tolerance_failures_and_missing(tmp_path: Path) -> None:
    """Out-of-tolerance values and missing KPIs in evaluated contexts fail loudly."""
    expected_path = tmp_path / "expected_kpis.csv"
    _write_synthetic_expected(expected_path)

    doc_path = tmp_path / "KPI_DEFINITIONS.md"
    shutil.copy2(PROJECT_ROOT / "docs" / "KPI_DEFINITIONS.md", doc_path)

    dax_path = tmp_path / "dax_results.csv"
    dax_path.write_text(
        "\n".join(
            [
                "kpi_id,filter_context,dax_value",
                "KPI-01,all,1000.05",
                "KPI-17b,all,4.290405",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    exit_code = main(
        [
            "--dax-results",
            str(dax_path),
            "--expected",
            str(expected_path),
            "--kpi-doc",
            str(doc_path),
        ]
    )
    assert exit_code == 1
    doc_text = doc_path.read_text(encoding="utf-8")
    assert "FAIL (tol 0.01)" in doc_text
    assert "FAIL (tol 1e-06)" in doc_text
    assert "MISSING IN DAX (all)" in doc_text
    assert "KPI-04 (Total Orders) [all]: missing" in doc_text
    assert pytest.approx(0.0) == 0.0


def test_compare_powerbi_kpis_accepts_tsv_paste_with_bracketed_measure_names(
    tmp_path: Path,
) -> None:
    """Tab-separated Power BI results grid paste with `[Measure Name]` headers maps to KPI IDs."""
    expected_path = tmp_path / "expected_kpis.csv"
    _write_synthetic_expected(expected_path)

    header = "\t".join(
        [
            "[filter_context]",
            "[Total Revenue]",
            "[Total Orders]",
            "[Late Delivery Rate]",
            "[On-Time Review Score]",
            "[Revenue Previous Month]",
        ]
    )
    tsv_paste = tmp_path / "dax_results.csv"
    tsv_paste.write_text(
        "\n".join(
            [
                header,
                "all\t1000.00\t10\t0.067731\t4.290386\t",
                "month_2018_05\t250.00\t\t\t\t200.00",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    result = compare_against_expected(expected_path, tsv_paste)
    assert result.evaluated_count == 6
    assert result.passed_count == 6
    assert result.failed_count == 0
    assert result.failures == []


def test_cli_returns_nonzero_cleanly_when_dax_results_missing(tmp_path: Path) -> None:
    """CLI exits with code 1 and logs actionable hint instead of crashing when file is absent."""
    missing_path = tmp_path / "missing_dax_results.csv"
    exit_code = main(["--dax-results", str(missing_path)])
    assert exit_code == 1
