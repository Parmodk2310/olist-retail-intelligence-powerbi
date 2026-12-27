"""Compare Power BI DAX scenario results against `powerbi/expected_scenarios.csv`."""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import PROJECT_ROOT
from src.logging_setup import configure_logging, log_event

LOGGER = logging.getLogger("retail_analytics.compare_powerbi_scenarios")

SCENARIO_TOLERANCE_BRL = 0.01

COLUMN_ALIASES: dict[str, str] = {
    "case_id": "case_id",
    "simulated scenario uplift brl": "uplift_brl",
    "expected_uplift_brl": "uplift_brl",
    "uplift_brl": "uplift_brl",
    "uplift": "uplift_brl",
    "simulated projected revenue": "projected_brl",
    "expected_projected_revenue_brl": "projected_brl",
    "projected_revenue_brl": "projected_brl",
    "projected_brl": "projected_brl",
    "projected": "projected_brl",
}


@dataclass(frozen=True)
class ScenarioComparisonResult:
    """Summary of Power BI Page 7 scenario verification."""

    comparison_df: pd.DataFrame
    failures: list[str]
    evaluated_count: int
    passed_count: int
    failed_count: int


def _parse_numeric(value: object) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null", "blank", "(blank)", "—", "-"}:
        return None
    cleaned = text.replace("R$", "").replace(",", "").strip()
    return float(cleaned)


def load_dax_scenario_results(dax_path: Path) -> pd.DataFrame:
    """Load Power BI scenario output (CSV or TSV grid paste, optional `[...]` brackets)."""
    if not dax_path.is_file():
        raise FileNotFoundError(f"Power BI scenario results file not found: {dax_path}")

    first_line = ""
    for line in dax_path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            first_line = line
            break
    sep = "\t" if "\t" in first_line else ","

    raw = pd.read_csv(dax_path, sep=sep, encoding="utf-8-sig")
    renamed: dict[str, str] = {}
    for col in raw.columns:
        cleaned = str(col).strip().strip("[]").strip()
        canonical = COLUMN_ALIASES.get(cleaned.lower(), cleaned)
        renamed[col] = canonical
    df = raw.rename(columns=renamed)

    for required in ("case_id", "uplift_brl", "projected_brl"):
        if required not in df.columns:
            raise ValueError(f"Scenario results file missing required column '{required}'.")

    rows: list[dict[str, object]] = []
    for _, row in df.iterrows():
        uplift = _parse_numeric(row["uplift_brl"])
        projected = _parse_numeric(row["projected_brl"])
        rows.append(
            {
                "case_id": str(row["case_id"]).strip(),
                "uplift_brl": uplift,
                "projected_brl": projected,
            }
        )
    return pd.DataFrame(rows)


def compare_scenarios_against_expected(
    expected_path: Path,
    dax_path: Path,
    *,
    tolerance_brl: float = SCENARIO_TOLERANCE_BRL,
) -> ScenarioComparisonResult:
    """Compare scenario Uplift and Projected values against `expected_scenarios.csv`."""
    expected_df = pd.read_csv(expected_path)
    dax_df = load_dax_scenario_results(dax_path)
    dax_lookup = {
        str(row["case_id"]): (row["uplift_brl"], row["projected_brl"])
        for _, row in dax_df.iterrows()
    }

    records: list[dict[str, object]] = []
    failures: list[str] = []
    evaluated_count = 0
    passed_count = 0
    failed_count = 0

    for _, exp in expected_df.iterrows():
        case_id = str(exp["case_id"]).strip()
        exp_uplift = float(exp["expected_uplift_brl"])
        exp_proj = float(exp["expected_projected_revenue_brl"])
        dax_pair = dax_lookup.get(case_id)

        for metric_name, exp_val, dax_raw in (
            (
                "Simulated Scenario Uplift BRL",
                exp_uplift,
                None if dax_pair is None else dax_pair[0],
            ),
            (
                "Simulated Projected Revenue",
                exp_proj,
                None if dax_pair is None else dax_pair[1],
            ),
        ):
            evaluated_count += 1
            if dax_raw is None:
                status = "MISSING_IN_DAX"
                diff = None
                failed_count += 1
                failures.append(
                    f"{case_id} ({metric_name}): missing in {dax_path.name} "
                    f"(expected {exp_val:.2f} BRL)"
                )
            else:
                dax_val = float(dax_raw)
                diff = dax_val - exp_val
                if abs(diff) <= tolerance_brl + 1e-12:
                    status = "PASS"
                    passed_count += 1
                else:
                    status = "FAIL"
                    failed_count += 1
                    failures.append(
                        f"{case_id} ({metric_name}): DAX={dax_val:.2f} vs "
                        f"expected={exp_val:.2f} BRL (diff={diff:+.4f}, tol={tolerance_brl})"
                    )

            records.append(
                {
                    "case_id": case_id,
                    "metric": metric_name,
                    "expected_brl": exp_val,
                    "dax_brl": dax_raw,
                    "diff_brl": diff,
                    "status": status,
                }
            )

    return ScenarioComparisonResult(
        comparison_df=pd.DataFrame(records),
        failures=failures,
        evaluated_count=evaluated_count,
        passed_count=passed_count,
        failed_count=failed_count,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Power BI Page 7 scenario verification."""
    configure_logging()
    parser = argparse.ArgumentParser(
        description="Compare Power BI Page 7 DAX scenario results to expected_scenarios.csv."
    )
    parser.add_argument(
        "--dax-results",
        type=Path,
        default=PROJECT_ROOT / "powerbi" / "dax_scenarios_results.csv",
        help="Path to exported Power BI scenario results CSV/TSV.",
    )
    parser.add_argument(
        "--expected",
        type=Path,
        default=PROJECT_ROOT / "powerbi" / "expected_scenarios.csv",
        help="Path to Python expected scenarios CSV.",
    )
    args = parser.parse_args(argv)

    try:
        result = compare_scenarios_against_expected(args.expected, args.dax_results)
    except (FileNotFoundError, ValueError) as exc:
        log_event(
            LOGGER,
            logging.ERROR,
            "powerbi_scenario_comparison_aborted",
            reason=str(exc),
            hint=(
                "Run powerbi/dax/validation_scenarios.dax in Power BI Desktop DAX Query View, "
                "copy the 6-row results grid, save to powerbi/dax_scenarios_results.csv, "
                "and re-run."
            ),
        )
        return 1

    log_event(
        LOGGER,
        logging.INFO,
        "powerbi_scenario_comparison_complete",
        evaluated=result.evaluated_count,
        passed=result.passed_count,
        failed=result.failed_count,
    )
    print(
        f"evaluated={result.evaluated_count} passed={result.passed_count} "
        f"failed={result.failed_count}"
    )
    for failure in result.failures:
        log_event(LOGGER, logging.ERROR, "powerbi_scenario_mismatch", detail=failure)

    return 0 if result.failed_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
