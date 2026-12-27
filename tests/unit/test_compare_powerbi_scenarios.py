"""Unit tests for comparing Power BI Page 7 scenario DAX results against expected CSV."""

from __future__ import annotations

from pathlib import Path

from src.analytics.scenarios import compute_expected_scenarios
from src.validation.compare_powerbi_scenarios import (
    compare_scenarios_against_expected,
    main,
)


def test_compare_powerbi_scenarios_passes_on_tsv_paste(tmp_path: Path) -> None:
    """Tab-separated Power BI scenario grid paste passes within 0.01 BRL tolerance."""
    expected_df = compute_expected_scenarios(
        baseline_forecast_brl=5093160.60,
        valid_revenue=13494400.74,
        valid_orders=98199,
        valid_customer_base=94990,
    )
    expected_path = tmp_path / "expected_scenarios.csv"
    expected_df.to_csv(expected_path, index=False, lineterminator="\n")

    lines = ["[case_id]\t[Simulated Scenario Uplift BRL]\t[Simulated Projected Revenue]"]
    for _, row in expected_df.iterrows():
        lines.append(
            f"{row['case_id']}\t{float(row['expected_uplift_brl']) + 0.004:.6f}\t"
            f"{float(row['expected_projected_revenue_brl']) - 0.004:.6f}"
        )
    dax_path = tmp_path / "dax_scenarios_results.csv"
    dax_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = compare_scenarios_against_expected(expected_path, dax_path)
    assert result.evaluated_count == 12
    assert result.passed_count == 12
    assert result.failed_count == 0
    assert result.failures == []


def test_compare_powerbi_scenarios_flags_mismatch_and_missing(tmp_path: Path) -> None:
    """Out-of-tolerance or missing scenario cases return exit code 1 cleanly."""
    expected_df = compute_expected_scenarios(
        baseline_forecast_brl=5093160.60,
        valid_revenue=13494400.74,
        valid_orders=98199,
        valid_customer_base=94990,
    )
    expected_path = tmp_path / "expected_scenarios.csv"
    expected_df.to_csv(expected_path, index=False, lineterminator="\n")

    dax_path = tmp_path / "dax_scenarios_results.csv"
    dax_path.write_text(
        "\n".join(
            [
                "case_id,Simulated Scenario Uplift BRL,Simulated Projected Revenue",
                "SCN-VAL-01,10.00,5093170.60",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    exit_code = main(["--dax-results", str(dax_path), "--expected", str(expected_path)])
    assert exit_code == 1
    assert (
        main(["--dax-results", str(tmp_path / "missing.csv"), "--expected", str(expected_path)])
        == 1
    )
