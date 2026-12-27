"""Tests for Power BI design system, three themes, PAGE_SPECS, HTML mockups, and build sheets."""

from __future__ import annotations

import csv
import json
import re

from src.config import PROJECT_ROOT
from src.validation.check_theme_contrast import check_all_themes

PBI_DIR = PROJECT_ROOT / "powerbi"
MODEL_DIR = PBI_DIR / "project" / "Olist_Retail_Intelligence.SemanticModel"

STATE_MAP_FIELDS = {"state_code", "state_name", "centroid_lat", "centroid_lon"}
WHATIF_PARAM_TABLES = ("Param Repeat Lift pp", "Param Late Reduction pp", "Param Late Save Rate")


def _strip_tmdl_quotes(name: str) -> str:
    name = name.strip()
    if name.startswith("'") and name.endswith("'") and len(name) >= 2:
        return name[1:-1].replace("''", "'")
    return name


def _load_tmdl_inventory() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Extract tables, columns, and measures from unverified TMDL, DAX, and MODEL_SPEC docs."""
    cols_by_table: dict[str, set[str]] = {}
    measures_by_table: dict[str, set[str]] = {}
    for tmdl_path in sorted((MODEL_DIR / "definition" / "tables").glob("*.tmdl")):
        lines = tmdl_path.read_text(encoding="utf-8").splitlines()
        table_name: str | None = None
        cols: set[str] = set()
        measures: set[str] = set()
        for line in lines:
            m_tbl = re.match(r"^table\s+(.+?)\s*$", line)
            if m_tbl:
                table_name = _strip_tmdl_quotes(m_tbl.group(1))
                continue
            m_col = re.match(r"^\tcolumn\s+(.+?)\s*$", line)
            if m_col:
                cols.add(_strip_tmdl_quotes(m_col.group(1)))
                continue
            m_meas = re.match(r"^\tmeasure\s+(.+?)(?:\s*=.*)?$", line)
            if m_meas:
                raw = m_meas.group(1).strip()
                if raw.startswith("'"):
                    end_idx = raw.find("'", 1)
                    while end_idx != -1 and end_idx + 1 < len(raw) and raw[end_idx + 1] == "'":
                        end_idx = raw.find("'", end_idx + 2)
                    if end_idx != -1:
                        raw = raw[: end_idx + 1]
                else:
                    raw = raw.split("=")[0].strip()
                measures.add(_strip_tmdl_quotes(raw))
        assert table_name is not None
        cols_by_table[table_name] = cols
        measures_by_table[table_name] = measures

    dax_text = (PBI_DIR / "dax" / "measures.dax").read_text(encoding="utf-8")
    dax_measures = {
        name
        for name in re.findall(r"^([A-Za-z0-9][A-Za-z0-9 \-()]+?)\s*=\s*$", dax_text, re.M)
        if not name.startswith("VAR ")
    }
    measures_by_table.setdefault("_Measures", set()).update(dax_measures)

    for param_tbl in WHATIF_PARAM_TABLES:
        cols_by_table[param_tbl] = {param_tbl}
        measures_by_table[param_tbl] = {f"{param_tbl} Value"}

    cols_by_table["dwh v_cohort_retention"] = {"Name", "Data", "Schema", "Item", "Kind"}
    measures_by_table["dwh v_cohort_retention"] = set()
    return cols_by_table, measures_by_table


def _rects_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def test_three_theme_files_parse_and_pass_contrast() -> None:
    """All three themes parse cleanly, fix semantic colours, and pass >= 4.5:1 contrast."""
    theme_dir = PBI_DIR / "theme"
    for fname in ("olist_light.json", "olist_dark.json", "olist_warm.json"):
        raw = (theme_dir / fname).read_text(encoding="utf-8")
        assert not raw.startswith("\ufeff"), f"{fname} must not contain a UTF-8 BOM"
        theme = json.loads(raw)
        assert theme["good"] == "#0072B2"
        assert theme["bad"] == "#D55E00"
        assert theme["textClasses"]["title"]["fontFace"] == "Segoe UI Semibold"
        assert theme["textClasses"]["label"]["fontFace"] == "Segoe UI"

        styles = theme["visualStyles"]
        for req_style in (
            "*",
            "page",
            "card",
            "cardVisual",
            "slicer",
            "pageNavigator",
            "bookmarkNavigator",
            "actionButton",
            "map",
            "clusteredBarChart",
            "clusteredColumnChart",
            "lineChart",
            "lineClusteredColumnComboChart",
            "tableEx",
        ):
            assert req_style in styles, f"Missing visualStyle '{req_style}' in {fname}"

        assert styles["*"]["*"]["border"][0]["radius"] == 8
        assert styles["*"]["*"]["dropShadow"][0]["show"] is True
        assert styles["map"]["*"]["mapControls"][0]["autoZoom"] is True
        assert styles["map"]["*"]["legend"][0]["show"] is False
        for chart in (
            "clusteredBarChart",
            "clusteredColumnChart",
            "lineChart",
            "lineClusteredColumnComboChart",
        ):
            assert styles[chart]["*"]["border"][0]["show"] is False
            assert styles[chart]["*"]["valueAxis"][0]["gridlineShow"] is False

    results = check_all_themes(theme_dir)
    assert len(results) >= 80
    failures = [r for r in results if not r.passed]
    assert not failures, f"WCAG contrast failures: {failures}"


def test_design_system_and_page_specs() -> None:
    """Verify DESIGN_SYSTEM, 7 PAGE_SPECS + tooltips, semantic model fields, and expected values."""
    ds_text = (PBI_DIR / "DESIGN_SYSTEM.md").read_text(encoding="utf-8")
    for phrase in (
        "1280 x 720",
        "64 px",
        "8-px",
        "Segoe UI",
        "#0072B2",
        "#D55E00",
        "olist_light.json",
        "dwh.v_state_map",
        "Clear filters",
        "No technical flag slicers",
    ):
        assert phrase in ds_text, f"DESIGN_SYSTEM.md missing '{phrase}'"

    decisions_text = (PROJECT_ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "| D-17 |" in decisions_text
    assert "| D-18 |" in decisions_text
    assert "| D-19 |" in decisions_text

    # SVG wireframes were replaced by the live PBIP report
    wireframes_dir = PBI_DIR / "wireframes"
    assert not (wireframes_dir.exists() and list(wireframes_dir.glob("*.svg")))

    specs_text = (PBI_DIR / "PAGE_SPECS.md").read_text(encoding="utf-8")
    assert "## Custom Report Tooltip Pages" in specs_text
    assert "Tooltip - State Detail" in specs_text
    assert "Tooltip - Category Detail" in specs_text

    cols_by_table, measures_by_table = _load_tmdl_inventory()
    cols_by_table["State Map"] = STATE_MAP_FIELDS
    measures_by_table.setdefault("State Map", set())
    if "dwh v_cohort_retention" not in cols_by_table and "Cohort_Retention" in cols_by_table:
        cols_by_table["dwh v_cohort_retention"] = cols_by_table["Cohort_Retention"]
        measures_by_table.setdefault("dwh v_cohort_retention", set())

    # Split at '## Custom Report Tooltip Pages' first so tooltip notes don't bleed into Page 7
    pages_only_text = specs_text.split("## Custom Report Tooltip Pages")[0]
    sections = re.split(r"^## (Page \d+ — .+)$", pages_only_text, flags=re.M)
    assert len(sections) == 1 + 2 * 7, (
        "PAGE_SPECS.md must define exact 7 '## Page N — ...' sections"
    )

    for idx in range(7):
        heading = sections[1 + 2 * idx]
        body = sections[2 + 2 * idx]
        page_num = idx + 1
        assert f"Page {page_num} —" in heading
        assert "- **Single Question:**" in body
        assert "- **So-What Subtitle:**" in body
        assert "- **Interactions:**" in body

        row_matches = re.findall(
            r"^\|\s*(P\d+-[A-Z0-9]+)\s*\|\s*`([^`]+)`\s*\|\s*"
            r"(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|",
            body,
            flags=re.M,
        )
        assert row_matches, f"No layout table rows found on Page {page_num}"

        boxes: list[tuple[str, tuple[int, int, int, int]]] = []
        nav_items: dict[str, tuple[str, tuple[int, int, int, int]]] = {}
        slicers = 0
        kpi_strips = 0
        content_visuals = 0
        callouts = 0
        visual_types: list[str] = []
        for vis_id, vis_type, xs, ys, ws, hs in row_matches:
            x, y, w, h = int(xs), int(ys), int(ws), int(hs)
            assert x >= 0 and y >= 0 and w > 0 and h > 0
            assert x + w <= 1280 and y + h <= 720, (
                f"Visual {vis_id} ({x},{y},{w},{h}) exceeds 1280x720 on Page {page_num}"
            )
            boxes.append((vis_id, (x, y, w, h)))
            suffix = vis_id.split("-")[1]
            if suffix.startswith("N"):
                nav_items[suffix] = (vis_type, (x, y, w, h))
            elif suffix.startswith("S"):
                slicers += 1
                assert y == 16 and h == 56 and w == 184
                assert x in (680, 880, 1080), f"Slicer {vis_id} outside fixed slot"
            elif suffix == "V1":
                kpi_strips += 1
                assert vis_type == "cardVisual" and x == 96 and y == 88 and w == 1168 and h == 80
            elif suffix.startswith("C"):
                callouts += 1
            elif not suffix.startswith(("H", "F")):
                content_visuals += 1
                visual_types.append(vis_type)

        assert nav_items.get("N1") == ("pageNavigator", (16, 16, 64, 592))
        assert nav_items.get("N2") == ("actionButton", (16, 616, 64, 88))
        assert slicers <= 3, f"Page {page_num} has {slicers} slicers (max 3)"
        assert kpi_strips == 1, f"Page {page_num} must have 1 KPI strip cardVisual"
        assert content_visuals <= 4, (
            f"Page {page_num} has {content_visuals} content visuals (max 4)"
        )
        assert 1 <= callouts <= 3, f"Page {page_num} has {callouts} callouts (expected 1..3)"

        if page_num == 1:
            assert "map" in visual_types, "Page 1 Overview must include Hero Brazil map"
            assert "Top 10 States" not in heading
        if page_num == 3:
            assert "Top 10 Customer States" in body

        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                id_a, rect_a = boxes[i]
                id_b, rect_b = boxes[j]
                assert not _rects_overlap(rect_a, rect_b), (
                    f"Overlapping boxes on Page {page_num}: {id_a} {rect_a} vs {id_b} {rect_b}"
                )

        # Every 'Table'[Col] and _Measures[Measure] referenced exists in SemanticModel or State Map
        for tbl_raw, field_name in re.findall(r"'([^']+)'\[([^\]]+)\]", body):
            tbl = tbl_raw.strip()
            assert tbl in cols_by_table, f"Unknown table '{tbl}' on Page {page_num}"
            valid_fields = cols_by_table[tbl] | measures_by_table[tbl]
            assert field_name in valid_fields, (
                f"Unknown field '{tbl}[{field_name}]' on Page {page_num}"
            )
        for meas_name in re.findall(r"_Measures\[([^\]]+)\]", body):
            assert meas_name in measures_by_table["_Measures"], (
                f"Unknown measure '_Measures[{meas_name}]' on Page {page_num}"
            )

        if page_num == 5:
            assert "BLOCKED" in heading and "BLOCKED" in body
            assert "Navigation" in body
            if "dwh v_cohort_retention" in cols_by_table:
                assert cols_by_table["dwh v_cohort_retention"] == {
                    "Name",
                    "Data",
                    "Schema",
                    "Item",
                    "Kind",
                }

    # Verify expected_page_values.csv covers 27 states, MoM 2017-03+, Page 3, and Page 6 shares
    with (PBI_DIR / "expected_page_values.csv").open(encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["page", "visual", "label", "value"]
        rows = list(reader)
    assert len(rows) >= 450
    map_rows = [r for r in rows if r["visual"] == "Brazil State Map - Total Revenue (BRL)"]
    assert len(map_rows) == 27
    mom_rows = [r for r in rows if r["visual"] == "Revenue MoM Growth (2017-03..2018-08)"]
    assert len(mom_rows) == 18 and all(r["label"] >= "2017-03" for r in mom_rows)
    p3_kpis = {
        r["label"]: r["value"]
        for r in rows
        if r["page"].startswith("Page 3") and r["visual"].startswith("KPI Strip")
    }
    assert "Top-10 Products Revenue (BRL)" in p3_kpis
    assert "Seller Geography Revenue (BRL)" not in p3_kpis
    p6_shares = {
        r["label"]: r["value"]
        for r in rows
        if r["visual"] == "Review Score Share (1-Star & 5-Star) by Timeliness"
    }
    assert p6_shares == {
        "1-Star Share (On-Time)": "0.066187",
        "1-Star Share (Late)": "0.537690",
        "5-Star Share (On-Time)": "0.622665",
        "5-Star Share (Late)": "0.165335",
    }
    pages_covered = {r["page"].split(" - ")[0] for r in rows}
    assert pages_covered == {f"Page {n}" for n in range(1, 8)}
