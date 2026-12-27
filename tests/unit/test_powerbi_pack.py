"""Validation tests for Power BI text artifacts, theme contrast, and PBIP/TMDL measures."""

from __future__ import annotations

import json
import re

from src.config import PROJECT_ROOT


def _relative_luminance(hex_color: str) -> float:
    rgb = [int(hex_color.lstrip("#")[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def test_powerbi_pack_deliverables_and_theme_contrast() -> None:
    """Guaranteed M8 pack files exist, have valid PQ headers, and meet >= 4.5:1 contrast."""
    pbi_dir = PROJECT_ROOT / "powerbi"
    pq_dir = pbi_dir / "power_query"
    assert not (pq_dir / "00_parameters.pq").exists()
    assert (pq_dir / "README.md").is_file()

    pq_files = sorted(pq_dir.glob("*.pq"))
    assert len(pq_files) == 14  # 2 parameter files + 12 table queries

    model_spec_text = (pbi_dir / "MODEL_SPEC.md").read_text(encoding="utf-8")
    spec_table_names = set(
        re.findall(r"^\|\s*`([^`]+)`\s*\|\s*`dwh\.[^`]+`", model_spec_text, re.M)
    )
    assert len(spec_table_names) == 12

    query_names: list[str] = []
    table_query_names: list[str] = []
    for pq in pq_files:
        lines = pq.read_text(encoding="utf-8").splitlines()
        assert len(lines) >= 4
        m = re.match(r"^// Query name in Power BI:\s*(.+)$", lines[0])
        assert m is not None, f"Missing line-1 Query name header in {pq.name}"
        qname = m.group(1).strip()
        query_names.append(qname)
        assert lines[1] == (
            "// Paste everything below into Home > New Source > Blank Query > Advanced Editor"
        ), f"Bad line-2 header in {pq.name}"
        assert lines[2] == "// Requires parameters PgServer and PgDatabase", (
            f"Bad line-3 header in {pq.name}"
        )

        body = "\n".join(lines[3:]).strip()
        # No .pq file may return a record expression
        assert not re.search(r"\bin\s*\[", body), f"Record return detected in {pq.name}"
        assert not body.startswith("["), f"Record literal detected in {pq.name}"

        if pq.name.startswith("00_"):
            assert "IsParameterQuery = true" in body
            assert not body.startswith("let")
        else:
            table_query_names.append(qname)
            assert body.startswith("let"), f"Table query {pq.name} must start with let"
            assert "PostgreSQL.Database(PgServer, PgDatabase)" in body
            assert 'Schema = "dwh"' in body

    assert len(set(query_names)) == len(query_names), "Duplicate Power BI query names found"
    assert set(table_query_names) == spec_table_names

    dax_text = (pbi_dir / "dax" / "measures.dax").read_text(encoding="utf-8")
    for measure in (
        "Total Revenue",
        "GMV",
        "Total Orders",
        "Average Order Value",
        "Repeat Customer Rate",
        "Late Delivery Rate",
        "Average Review Score",
    ):
        assert measure in dax_text

    dax_measures = [
        name
        for name in re.findall(r"^([A-Za-z0-9][A-Za-z0-9 \-()]+?)\s*=\s*$", dax_text, re.M)
        if not name.startswith("VAR ")
    ]
    dqv_text = (pbi_dir / "dax" / "measures_dax_query_view.dax").read_text(encoding="utf-8")
    dqv_scenarios_text = (pbi_dir / "dax" / "measures_scenarios_dax_query_view.dax").read_text(
        encoding="utf-8"
    )
    for label, text, expected_count in (
        ("measures_dax_query_view.dax", dqv_text, 28),
        ("measures_scenarios_dax_query_view.dax", dqv_scenarios_text, 2),
    ):
        assert len(re.findall(r"^DEFINE\s*$", text, re.M)) == 1, (
            f"{label} must have exactly one DEFINE line at the top"
        )
        assert not re.search(r"^\s*DEFINE\s+MEASURE\b", text, re.M), (
            f"{label} must not repeat DEFINE before MEASURE"
        )
        assert "// Display Folder:" in text
        assert "UNVERIFIED" in text
        assert (
            len(re.findall(r"^MEASURE '_Measures'\[([^\]]+)\]\s*=", text, re.M)) == expected_count
        )

    core_measures = re.findall(r"^MEASURE '_Measures'\[([^\]]+)\]\s*=", dqv_text, re.M)
    scenario_measures = re.findall(
        r"^MEASURE '_Measures'\[([^\]]+)\]\s*=", dqv_scenarios_text, re.M
    )
    defined_measures = core_measures + scenario_measures
    assert len(defined_measures) == len(dax_measures) == 30
    assert defined_measures == dax_measures

    theme = json.loads((pbi_dir / "theme" / "olist_theme.json").read_text(encoding="utf-8-sig"))
    assert theme["textClasses"]["callout"]["fontFace"] == "Segoe UI"
    assert _contrast_ratio(theme["foreground"], theme["background"]) >= 4.5
    assert _contrast_ratio(theme["textClasses"]["label"]["color"], "#FFFFFF") >= 4.5

    page_specs = (pbi_dir / "PAGE_SPECS.md").read_text(encoding="utf-8")
    for page_num in range(1, 8):
        assert f"Page {page_num}" in page_specs
    assert (
        "Scenario results are an illustration, not a forecast of real impact. "
        "The repeat-rate lift, late-order reduction and save rate are assumptions you can change. "
        "The only verified input is the baseline forecast."
    ) in page_specs

    assert (pbi_dir / "VALIDATION_CHECKLIST.md").is_file()
    whatif_md = (pbi_dir / "WHATIF_PARAMETERS.md").read_text(encoding="utf-8")
    assert "UNVERIFIED" in whatif_md
    assert "[Param Repeat Lift pp Value]" in whatif_md
    assert "[Param Late Reduction pp Value]" in whatif_md
    assert "[Param Late Save Rate Value]" in whatif_md
    assert "Assumption, not a measured value" in whatif_md
    assert not list(PROJECT_ROOT.rglob("*.pbix"))

    # Verify star-schema isolation: Delivered Revenue and review scores do not filter Fact Orders
    assert "'Fact Order Items'[is_delivered] = TRUE ()" in dax_text
    assert "'Fact Orders'[is_delivered]" not in dax_text.split("Repeat Customer Rate")[0]
    assert "'Fact Reviews'[is_latest_order_review] = TRUE ()" in dax_text
    review_section = dax_text.split("Average Review Score")[1].split(
        "Category Revenue Contribution"
    )[0]
    assert "'Fact Orders'[is_delivered]" not in review_section
    assert "'Fact Orders'[is_late]" not in review_section
    assert "94990" not in dax_text
    assert "DISTINCTCOUNT ( 'Fact Orders'[customer_key] )" in dax_text
    assert "[Param Repeat Lift pp Value]" in dax_text
    assert "[Param Late Reduction pp Value]" in dax_text
    assert "[Param Late Save Rate Value]" in dax_text
    assert "Assumption, not a measured value" in dax_text
    assert "'Fact Order Items'[is_delivered] = TRUE ()" in dqv_text
    assert "'Fact Reviews'[is_latest_order_review] = TRUE ()" in dqv_text
    assert "'Fact Orders'[is_late_known] = TRUE ()" in dax_text
    assert "'Fact Reviews'[is_late_known] = TRUE ()" in dax_text
    assert "'Fact Orders'[is_late_known] = TRUE ()" in dqv_text
    assert "'Fact Reviews'[is_late_known] = TRUE ()" in dqv_text
    assert "ISBLANK ( 'Fact Orders'" not in dax_text
    assert "ISBLANK ( 'Fact Reviews'" not in dax_text
    assert "ISBLANK ( 'Fact Orders'" not in dqv_text
    assert "ISBLANK ( 'Fact Reviews'" not in dqv_text
    assert "94990" not in dqv_scenarios_text
    assert "DISTINCTCOUNT ( 'Fact Orders'[customer_key] )" in dqv_scenarios_text
    assert "[Param Repeat Lift pp Value]" in dqv_scenarios_text
    assert "[Param Late Reduction pp Value]" in dqv_scenarios_text
    assert "[Param Late Save Rate Value]" in dqv_scenarios_text
    assert "// EVALUATE" in dqv_scenarios_text
    assert "Assumption, not a measured value" in dqv_scenarios_text

    diag_dax = (pbi_dir / "dax" / "diagnose_late_rate.dax").read_text(encoding="utf-8")
    assert "UNVERIFIED" in diag_dax
    assert "EVALUATE" in diag_dax
    assert "is_late_known" in diag_dax

    val_dax = (pbi_dir / "dax" / "validation_queries.dax").read_text(encoding="utf-8")
    assert "UNVERIFIED" in val_dax
    assert len(re.findall(r"^EVALUATE\b", val_dax, re.M)) == 1
    assert "UNION (" in val_dax
    assert '"filter_context"' in val_dax
    for ctx in ('"all"', '"month_2018_05"', '"state_SP"', '"category_health_beauty"'):
        assert ctx in val_dax
    for col_name in (
        '"Total Revenue"',
        '"Late Delivery Rate"',
        '"On-Time Review Score"',
        '"RFM Customer Count"',
    ):
        assert col_name in val_dax

    val_scn_dax = (pbi_dir / "dax" / "validation_scenarios.dax").read_text(encoding="utf-8")
    assert "UNVERIFIED" in val_scn_dax
    assert len(re.findall(r"^DEFINE\b", val_scn_dax, re.M)) == 1
    assert len(re.findall(r"^EVALUATE\b", val_scn_dax, re.M)) == 1
    assert "UNION (" in val_scn_dax
    assert '"case_id"' in val_scn_dax
    for cid in ("SCN-VAL-01", "SCN-VAL-02", "SCN-VAL-03", "SCN-VAL-04", "SCN-VAL-05", "SCN-VAL-06"):
        assert cid in val_scn_dax

    exp_scn_csv = (pbi_dir / "expected_scenarios.csv").read_text(encoding="utf-8")
    assert "Simulated, assumption-driven" in exp_scn_csv
    for cid in ("SCN-VAL-01", "SCN-VAL-02", "SCN-VAL-03", "SCN-VAL-04", "SCN-VAL-05", "SCN-VAL-06"):
        assert cid in exp_scn_csv


def test_power_query_star_schema_columns() -> None:
    """Power Query M scripts include denormalized star-schema flags required by DAX."""
    pq_dir = PROJECT_ROOT / "powerbi" / "power_query"
    items_pq = (pq_dir / "fact_order_items.pq").read_text(encoding="utf-8")
    orders_pq = (pq_dir / "fact_orders.pq").read_text(encoding="utf-8")
    reviews_pq = (pq_dir / "fact_reviews.pq").read_text(encoding="utf-8")
    assert '"is_delivered"' in items_pq
    assert '"is_late_known"' in orders_pq
    assert 'Item = "fact_reviews"' in reviews_pq
    assert '"purchase_date_key"' in reviews_pq
    assert '"is_latest_order_review"' in reviews_pq
    assert '"is_delivered"' in reviews_pq
    assert '"is_late_known"' in reviews_pq
    assert '"is_late"' in reviews_pq


def _extract_measure_body(text: str, measure_name: str, style: str) -> str:
    """Extract the DAX expression body for one named measure from a DAX, DQV, TMDL, or MD file."""
    escaped = re.escape(measure_name)
    if style == "dax":
        header_re = re.compile(rf"^{escaped}\s*=\s*$", re.M)
        stop_re = re.compile(r"^(?!VAR\s)[A-Za-z0-9][A-Za-z0-9 \-()]+?\s*=\s*$", re.M)
    elif style == "dqv":
        header_re = re.compile(rf"^MEASURE\s+'_Measures'\[{escaped}\]\s*=", re.M)
        stop_re = re.compile(r"^(?:MEASURE\s+'_Measures'\[|EVALUATE\b)", re.M)
    elif style == "tmdl":
        header_re = re.compile(rf"^\tmeasure\s+(?:'{escaped}'|{escaped})\s*=", re.M)
        stop_re = re.compile(r"^(?:\tmeasure\s+|\tpartition\s+)", re.M)
    elif style == "md":
        header_re = re.compile(rf"^{escaped}\s*=\s*$", re.M)
        stop_re = re.compile(r"^(?:(?!VAR\s)[A-Za-z0-9][A-Za-z0-9 \-()]+?\s*=\s*$|```)", re.M)
    else:
        raise ValueError(f"Unsupported measure extraction style: {style}")

    start_match = header_re.search(text)
    assert start_match is not None, f"Measure {measure_name!r} not found ({style})"
    rest = text[start_match.end() :]
    stop_match = stop_re.search(rest)
    return rest[: stop_match.start()] if stop_match else rest


def test_delivery_measures_use_is_late_known_without_isblank() -> None:
    """Delivery measures must filter is_late_known = TRUE() without ISBLANK(...is_late...)."""
    targets: list[tuple[str, str]] = [
        ("powerbi/dax/measures.dax", "dax"),
        ("powerbi/dax/measures_dax_query_view.dax", "dqv"),
        (
            "powerbi/project/Olist_Retail_Intelligence.SemanticModel/definition/tables/_Measures.tmdl",
            "tmdl",
        ),
        ("docs/DAX_LIBRARY.md", "md"),
    ]
    delivery_measures = (
        "Late Delivery Rate",
        "On-Time Review Score",
        "Late Delivery Review Score",
    )
    isblank_is_late_re = re.compile(r"ISBLANK\s*\([^)]*is_late", re.IGNORECASE)

    for rel_path, style in targets:
        text = (PROJECT_ROOT / rel_path).read_text(encoding="utf-8")
        for measure_name in delivery_measures:
            body = _extract_measure_body(text, measure_name, style)
            code_only = "\n".join(
                line for line in body.splitlines() if not line.lstrip().startswith(("//", "--"))
            )
            assert "is_late_known" in code_only, (
                f"{rel_path}: measure '{measure_name}' is missing is_late_known"
            )
            assert not isblank_is_late_re.search(body), (
                f"{rel_path}: measure '{measure_name}' uses disallowed ISBLANK(...is_late...)"
            )
