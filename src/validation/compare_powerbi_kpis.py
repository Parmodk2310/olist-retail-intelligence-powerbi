"""Compare Power BI DAX KPI results against SQL `powerbi/expected_kpis.csv`.

Reads `powerbi/dax_results.csv` (either wide 4-context output from
`powerbi/dax/validation_queries.dax` or long `(kpi_id, filter_context, dax_value)` format),
checks every KPI against `powerbi/expected_kpis.csv` using the documented tolerances in
`docs/KPI_DEFINITIONS.md`, updates the reconciliation matrix in `docs/KPI_DEFINITIONS.md`,
and reports all mismatches or missing DAX-backed KPIs.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import PROJECT_ROOT
from src.logging_setup import configure_logging, log_event

LOGGER = logging.getLogger("retail_analytics.compare_powerbi")

TOLERANCE_BY_UNIT: dict[str, float] = {
    "orders": 0.0,
    "customers": 0.0,
    "BRL": 0.01,
    "ratio": 1e-6,
    "days": 1e-6,
    "score_1_to_5": 1e-6,
}

KPI_ID_PATTERN = re.compile(r"(KPI-\d+[a-z]?)", re.IGNORECASE)
SUMMARY_SECTION_HEADING = "### Power BI 4-Context Reconciliation Summary"

MEASURE_NAME_TO_KPI_ID: dict[str, str] = {
    "total revenue": "KPI-01",
    "gmv": "KPI-02",
    "delivered revenue": "KPI-03",
    "total orders": "KPI-04",
    "average order value": "KPI-05",
    "unique customers": "KPI-06",
    "revenue previous month": "KPI-07",
    "revenue mom growth": "KPI-08",
    "revenue previous year": "KPI-09",
    "revenue yoy growth": "KPI-10",
    "ytd revenue": "KPI-11",
    "rolling 3-month revenue": "KPI-12",
    "repeat customer rate": "KPI-13",
    "average delivery days": "KPI-14",
    "late delivery rate": "KPI-15",
    "average delay days": "KPI-16",
    "delivery delay days": "KPI-16",
    "average review score": "KPI-17",
    "on-time review score": "KPI-17b",
    "late delivery review score": "KPI-17c",
    "category revenue contribution": "KPI-18",
    "top-10 products revenue share": "KPI-19",
    "payment reconciliation net gap": "KPI-20",
    "rfm customer count": "KPI-21",
    "rfm scored valid customers": "KPI-21",
}


@dataclass(frozen=True)
class ReconciliationResult:
    """Summary of Power BI vs. SQL KPI reconciliation."""

    comparison_df: pd.DataFrame
    failures: list[str]
    evaluated_count: int
    passed_count: int
    failed_count: int


def _normalize_kpi_id(raw: str) -> str:
    cleaned = raw.strip().strip("[]").strip()
    mapped = MEASURE_NAME_TO_KPI_ID.get(cleaned.lower())
    if mapped is not None:
        return mapped
    match = KPI_ID_PATTERN.search(cleaned)
    if not match:
        raise ValueError(f"Could not extract KPI identifier from '{raw}'")
    token = match.group(1)
    prefix, rest = token.split("-", 1)
    digits = "".join(ch for ch in rest if ch.isdigit())
    suffix = "".join(ch for ch in rest if ch.isalpha()).lower()
    return f"{prefix.upper()}-{digits}{suffix}"


def _column_is_kpi(col: str) -> bool:
    cleaned = col.strip().strip("[]").strip()
    return cleaned.lower() in MEASURE_NAME_TO_KPI_ID or KPI_ID_PATTERN.search(cleaned) is not None


def _parse_numeric(value: object) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null", "blank", "(blank)", "—", "-"}:
        return None
    cleaned = text.replace("R$", "").replace(",", "").strip()
    return float(cleaned)


def load_dax_results(dax_path: Path) -> pd.DataFrame:
    """Load Power BI DAX export (CSV or tab-separated Power BI results grid paste)."""
    if not dax_path.is_file():
        raise FileNotFoundError(f"Power BI results file not found: {dax_path}")

    first_line = ""
    for line in dax_path.read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            first_line = line
            break
    sep = "\t" if "\t" in first_line else ","

    raw = pd.read_csv(dax_path, sep=sep, encoding="utf-8-sig")
    raw.columns = [str(col).strip().strip("[]") for col in raw.columns]
    lower_map = {col.lower(): col for col in raw.columns}

    if "filter_context" not in lower_map:
        raise ValueError("Input file must contain a 'filter_context' column.")
    ctx_col = lower_map["filter_context"]

    if "kpi_id" in lower_map:
        kpi_col = lower_map["kpi_id"]
        val_col = next(
            (
                lower_map[candidate]
                for candidate in ("dax_value", "powerbi_value", "value", "actual_value")
                if candidate in lower_map
            ),
            None,
        )
        if val_col is None:
            raise ValueError(
                "Long-format input must contain dax_value, powerbi_value, value, or actual_value."
            )
        rows = []
        for _, row in raw.iterrows():
            parsed = _parse_numeric(row[val_col])
            if parsed is None:
                continue
            rows.append(
                {
                    "kpi_id": _normalize_kpi_id(str(row[kpi_col])),
                    "filter_context": str(row[ctx_col]).strip(),
                    "dax_value": parsed,
                }
            )
        return pd.DataFrame(rows, columns=["kpi_id", "filter_context", "dax_value"])

    kpi_cols = [col for col in raw.columns if _column_is_kpi(col)]
    if not kpi_cols:
        raise ValueError("Wide-format input must contain at least one KPI or measure column.")

    rows = []
    for _, row in raw.iterrows():
        ctx = str(row[ctx_col]).strip()
        for col in kpi_cols:
            parsed = _parse_numeric(row[col])
            if parsed is None:
                continue
            rows.append(
                {
                    "kpi_id": _normalize_kpi_id(col),
                    "filter_context": ctx,
                    "dax_value": parsed,
                }
            )
    return pd.DataFrame(rows, columns=["kpi_id", "filter_context", "dax_value"])


def _format_value(val: float, unit: str) -> str:
    if unit in {"orders", "customers"}:
        return f"{round(val)}"
    if unit == "BRL":
        return f"{val:.2f}"
    return f"{val:.6f}"


def _format_diff(diff: float, unit: str) -> str:
    if unit in {"orders", "customers"}:
        return f"{round(diff):+d}" if round(diff) != 0 else "0"
    if unit == "BRL":
        return f"{diff:+.2f}" if abs(diff) >= 0.005 else "0.00"
    return f"{diff:+.6f}" if abs(diff) >= 5e-7 else "0.000000"


def compare_against_expected(
    expected_path: Path,
    dax_path: Path,
) -> ReconciliationResult:
    """Compare Power BI DAX values against `expected_kpis.csv` tolerances."""
    expected_df = pd.read_csv(expected_path)
    dax_df = load_dax_results(dax_path)
    present_contexts = set(dax_df["filter_context"].unique())

    dax_lookup: dict[tuple[str, str], float] = {
        (str(r["kpi_id"]), str(r["filter_context"])): float(r["dax_value"])
        for _, r in dax_df.iterrows()
    }

    records: list[dict[str, object]] = []
    failures: list[str] = []
    evaluated_count = 0
    passed_count = 0
    failed_count = 0

    for _, exp in expected_df.iterrows():
        kpi_id = str(exp["kpi_id"]).strip()
        kpi_name = str(exp["kpi_name"]).strip()
        ctx = str(exp["filter_context"]).strip()
        unit = str(exp["unit"]).strip()
        sql_val = float(exp["sql_value"])
        tol = TOLERANCE_BY_UNIT.get(unit, 1e-6)

        dax_val = dax_lookup.get((kpi_id, ctx))
        diff: float | None = None

        if kpi_id == "KPI-22" and dax_val is None:
            status = "NO_DAX_MEASURE"
        elif dax_val is None:
            if ctx in present_contexts:
                status = "MISSING_IN_DAX"
                failed_count += 1
                failures.append(
                    f"{kpi_id} ({kpi_name}) [{ctx}]: missing in {dax_path.name} "
                    f"(expected {_format_value(sql_val, unit)} {unit})"
                )
            else:
                status = "CONTEXT_NOT_RUN"
        else:
            evaluated_count += 1
            diff = dax_val - sql_val
            if abs(diff) <= tol + 1e-12:
                status = "PASS"
                passed_count += 1
            else:
                status = "FAIL"
                failed_count += 1
                failures.append(
                    f"{kpi_id} ({kpi_name}) [{ctx}]: DAX={_format_value(dax_val, unit)} vs "
                    f"SQL={_format_value(sql_val, unit)} {unit} "
                    f"(diff={diff:+.6f}, tol={tol})"
                )

        records.append(
            {
                "kpi_id": kpi_id,
                "kpi_name": kpi_name,
                "filter_context": ctx,
                "unit": unit,
                "sql_value": sql_val,
                "dax_value": dax_val,
                "diff": diff,
                "tolerance": tol,
                "status": status,
            }
        )

    return ReconciliationResult(
        comparison_df=pd.DataFrame(records),
        failures=failures,
        evaluated_count=evaluated_count,
        passed_count=passed_count,
        failed_count=failed_count,
    )


def update_kpi_definitions_doc(doc_path: Path, result: ReconciliationResult) -> None:
    """Update the Reconciliation matrix and 4-context summary in `docs/KPI_DEFINITIONS.md`."""
    lines = doc_path.read_text(encoding="utf-8").splitlines()

    comp_lookup: dict[tuple[str, str], pd.Series[object]] = {
        (str(row["kpi_id"]), str(row["filter_context"])): row
        for _, row in result.comparison_df.iterrows()
    }

    updated_lines: list[str] = []
    in_matrix = False
    skip_summary = False

    for line in lines:
        if line.startswith("## Reconciliation matrix"):
            in_matrix = True
            updated_lines.append(line)
            continue

        if line.startswith(SUMMARY_SECTION_HEADING):
            skip_summary = True
            continue

        if skip_summary:
            if not line.strip():
                skip_summary = False
                continue
            if line.startswith("## ") or line.startswith("### "):
                skip_summary = False
            else:
                continue

        if in_matrix and line.startswith("| KPI-"):
            parts = [p.strip() for p in line.strip().strip("|").split("|")]
            if len(parts) == 6:
                label, sql_col, py_col, _old_dax, _old_diff, old_status = parts
                kpi_id = _normalize_kpi_id(label)
                ctx = "month_2018_05" if "`2018-05`" in label else "all"
                match_row = comp_lookup.get((kpi_id, ctx))
                if match_row is not None and match_row["status"] in {"PASS", "FAIL"}:
                    unit = str(match_row["unit"])
                    dax_num = float(match_row["dax_value"])
                    diff_num = float(match_row["diff"])
                    unit_suffix = (
                        f" {unit}" if unit in {"BRL", "orders", "customers", "days"} else ""
                    )
                    dax_str = f"`{_format_value(dax_num, unit)}`{unit_suffix}"
                    diff_str = f"`{_format_diff(diff_num, unit)}`"
                    status_str = (
                        "DAX = SQL (within tol)"
                        if match_row["status"] == "PASS"
                        else f"FAIL (tol {match_row['tolerance']})"
                    )
                    updated_lines.append(
                        f"| {label} | {sql_col} | {py_col} "
                        f"| {dax_str} | {diff_str} | {status_str} |"
                    )
                    continue
                if match_row is not None and match_row["status"] == "MISSING_IN_DAX":
                    updated_lines.append(
                        f"| {label} | {sql_col} | {py_col} | | | MISSING IN DAX ({ctx}) |"
                    )
                    continue
                updated_lines.append(
                    f"| {label} | {sql_col} | {py_col} | {_old_dax} | {_old_diff} | {old_status} |"
                )
                continue

        if in_matrix and line.strip() == "" and updated_lines and updated_lines[-1].startswith("|"):
            in_matrix = False
            updated_lines.append("")
            updated_lines.append(SUMMARY_SECTION_HEADING)
            updated_lines.append(
                f"- Evaluated: `{result.evaluated_count}` | Passed: `{result.passed_count}` "
                f"| Failed/Missing: `{result.failed_count}`"
            )
            if result.failures:
                updated_lines.append("- Failures:")
                for failure in result.failures:
                    updated_lines.append(f"  - `{failure}`")
            else:
                updated_lines.append("- Failures: None (all evaluated contexts within tolerance).")
            updated_lines.append("")
            continue

        updated_lines.append(line)

    doc_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Power BI vs. SQL KPI reconciliation."""
    configure_logging()
    parser = argparse.ArgumentParser(
        description="Compare Power BI DAX KPI results to SQL expected."
    )
    parser.add_argument(
        "--dax-results",
        type=Path,
        default=PROJECT_ROOT / "powerbi" / "dax_results.csv",
        help="Path to exported Power BI DAX results CSV.",
    )
    parser.add_argument(
        "--expected",
        type=Path,
        default=PROJECT_ROOT / "powerbi" / "expected_kpis.csv",
        help="Path to SQL expected KPIs CSV.",
    )
    parser.add_argument(
        "--kpi-doc",
        type=Path,
        default=PROJECT_ROOT / "docs" / "KPI_DEFINITIONS.md",
        help="Path to KPI definitions Markdown file to update.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Compare without writing changes to docs/KPI_DEFINITIONS.md.",
    )
    args = parser.parse_args(argv)

    try:
        result = compare_against_expected(args.expected, args.dax_results)
    except (FileNotFoundError, ValueError) as exc:
        log_event(
            LOGGER,
            logging.ERROR,
            "powerbi_kpi_comparison_aborted",
            reason=str(exc),
            hint=(
                "Run powerbi/dax/validation_queries.dax in Power BI Desktop DAX Query View, "
                "copy the 4-row results grid, save to powerbi/dax_results.csv "
                "(PowerShell: Get-Clipboard | Set-Content -Encoding UTF8 "
                "powerbi\\dax_results.csv), and re-run."
            ),
        )
        return 1

    if not args.check_only:
        update_kpi_definitions_doc(args.kpi_doc, result)

    log_event(
        LOGGER,
        logging.INFO,
        "powerbi_kpi_comparison_complete",
        evaluated=result.evaluated_count,
        passed=result.passed_count,
        failed=result.failed_count,
    )
    for failure in result.failures:
        log_event(LOGGER, logging.ERROR, "powerbi_kpi_mismatch", detail=failure)

    return 0 if result.failed_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
