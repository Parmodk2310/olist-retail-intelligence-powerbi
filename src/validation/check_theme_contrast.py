"""Check WCAG 2.1 text/background contrast ratios for Power BI theme JSON files."""

from __future__ import annotations

import argparse
import json
import logging
import pathlib
import sys
from dataclasses import dataclass
from typing import Any

from src.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

MIN_WCAG_AA_RATIO = 4.5


@dataclass(frozen=True)
class ContrastResult:
    """Contrast evaluation for a single text/background colour pair within a theme."""

    theme_file: str
    pair_name: str
    fg_hex: str
    bg_hex: str
    ratio: float
    passed: bool


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance for a `#RRGGBB` colour string."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex colour, got {hex_color!r}")
    rgb = [int(cleaned[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Compute WCAG contrast ratio (>= 1.0) between foreground and background hex colours."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _extract_fill(obj: Any) -> str | None:
    if isinstance(obj, dict):
        if "solid" in obj and isinstance(obj["solid"], dict):
            val = obj["solid"].get("color")
            return val if isinstance(val, str) else None
        val = obj.get("color")
        return val if isinstance(val, str) else None
    return None


def _get_visual_style(theme: dict[str, Any], visual: str, prop: str) -> dict[str, Any]:
    styles = theme.get("visualStyles", {})
    section = styles.get(visual, {}).get("*", {}).get(prop, [])
    if isinstance(section, list) and section and isinstance(section[0], dict):
        return section[0]
    return {}


def check_theme_contrast(
    theme_path: pathlib.Path,
    min_ratio: float = MIN_WCAG_AA_RATIO,
) -> list[ContrastResult]:
    """Validate all text-vs-background colour pairs in a Power BI theme JSON file."""
    theme = json.loads(theme_path.read_text(encoding="utf-8"))
    page_bg = (
        _extract_fill(_get_visual_style(theme, "page", "background").get("color"))
        or theme["background"]
    )
    card_bg = (
        _extract_fill(_get_visual_style(theme, "*", "background").get("color"))
        or theme["background"]
    )

    pairs: list[tuple[str, str, str]] = [
        ("foreground vs page background", theme["foreground"], page_bg),
        ("foreground vs visual background", theme["foreground"], card_bg),
    ]

    for cls_name, cls_spec in theme.get("textClasses", {}).items():
        if isinstance(cls_spec, dict) and isinstance(cls_spec.get("color"), str):
            pairs.append((f"textClasses.{cls_name} vs visual bg", cls_spec["color"], card_bg))

    title_color = _extract_fill(_get_visual_style(theme, "*", "title").get("fontColor"))
    if title_color:
        pairs.append(("visual title vs visual bg", title_color, card_bg))

    subtitle_color = _extract_fill(_get_visual_style(theme, "*", "subTitle").get("fontColor"))
    if subtitle_color:
        pairs.append(("visual subTitle vs visual bg", subtitle_color, card_bg))

    lbl_color = _extract_fill(_get_visual_style(theme, "card", "labels").get("color"))
    if lbl_color:
        pairs.append(("card.labels vs visual bg", lbl_color, card_bg))

    for sub in ("value", "label"):
        cv_color = _extract_fill(_get_visual_style(theme, "cardVisual", sub).get("fontColor"))
        if cv_color:
            pairs.append((f"cardVisual.{sub} vs visual bg", cv_color, card_bg))

    slicer_hdr = _get_visual_style(theme, "slicer", "header")
    slicer_hdr_fg = _extract_fill(slicer_hdr.get("fontColor"))
    if slicer_hdr_fg:
        pairs.append(("slicer.header vs visual bg", slicer_hdr_fg, card_bg))

    slicer_itm = _get_visual_style(theme, "slicer", "items")
    slicer_itm_fg = _extract_fill(slicer_itm.get("fontColor"))
    slicer_itm_bg = _extract_fill(slicer_itm.get("background")) or card_bg
    if slicer_itm_fg:
        pairs.append(("slicer.items vs slicer bg", slicer_itm_fg, slicer_itm_bg))

    for chart in ("clusteredBarChart", "lineChart"):
        for axis in ("categoryAxis", "valueAxis"):
            ax_fg = _extract_fill(_get_visual_style(theme, chart, axis).get("labelColor"))
            if ax_fg:
                pairs.append((f"{chart}.{axis} vs visual bg", ax_fg, card_bg))
        dl_fg = _extract_fill(_get_visual_style(theme, chart, "labels").get("color"))
        if dl_fg:
            pairs.append((f"{chart}.labels vs visual bg", dl_fg, card_bg))

    tbl_hdr = _get_visual_style(theme, "tableEx", "columnHeaders")
    tbl_hdr_fg = _extract_fill(tbl_hdr.get("fontColor"))
    tbl_hdr_bg = _extract_fill(tbl_hdr.get("backColor")) or card_bg
    if tbl_hdr_fg:
        pairs.append(("tableEx.columnHeaders vs header bg", tbl_hdr_fg, tbl_hdr_bg))

    tbl_val = _get_visual_style(theme, "tableEx", "values")
    tbl_val_fg = _extract_fill(tbl_val.get("fontColorPrimary"))
    tbl_val_bg = _extract_fill(tbl_val.get("backColorPrimary")) or card_bg
    if tbl_val_fg:
        pairs.append(("tableEx.valuesPrimary vs row bg", tbl_val_fg, tbl_val_bg))
    tbl_alt_fg = _extract_fill(tbl_val.get("fontColorSecondary"))
    tbl_alt_bg = _extract_fill(tbl_val.get("backColorSecondary")) or card_bg
    if tbl_alt_fg:
        pairs.append(("tableEx.valuesSecondary vs alt row bg", tbl_alt_fg, tbl_alt_bg))

    tooltip_style = _get_visual_style(theme, "*", "visualTooltip")
    tt_bg = _extract_fill(tooltip_style.get("background"))
    tt_title = _extract_fill(tooltip_style.get("titleFontColor"))
    tt_val = _extract_fill(tooltip_style.get("valueFontColor"))
    if tt_bg and tt_title:
        pairs.append(("visualTooltip.title vs tooltip bg", tt_title, tt_bg))
    if tt_bg and tt_val:
        pairs.append(("visualTooltip.value vs tooltip bg", tt_val, tt_bg))

    styles = theme.get("visualStyles", {})
    for nav_visual in ("pageNavigator", "bookmarkNavigator", "actionButton"):
        nav_star = styles.get(nav_visual, {}).get("*", {})
        fills = {
            entry.get("$id", "default"): _extract_fill(entry.get("fillColor"))
            for entry in nav_star.get("fill", [])
            if isinstance(entry, dict)
        }
        texts = {
            entry.get("$id", "default"): _extract_fill(entry.get("fontColor"))
            for entry in nav_star.get("text", [])
            if isinstance(entry, dict)
        }
        for state_id in ("default", "selected"):
            if fills.get(state_id) and texts.get(state_id):
                pairs.append(
                    (
                        f"{nav_visual}.text[{state_id}] vs fill[{state_id}]",
                        texts[state_id],
                        fills[state_id],
                    )  # type: ignore[arg-type]
                )

    results: list[ContrastResult] = []
    for name, fg, bg in pairs:
        ratio = contrast_ratio(fg, bg)
        results.append(
            ContrastResult(
                theme_file=theme_path.name,
                pair_name=name,
                fg_hex=fg,
                bg_hex=bg,
                ratio=round(ratio, 2),
                passed=ratio >= min_ratio,
            )
        )
    return results


def check_all_themes(
    theme_dir: pathlib.Path | None = None,
    min_ratio: float = MIN_WCAG_AA_RATIO,
) -> list[ContrastResult]:
    """Validate WCAG contrast across light, dark, and warm Power BI theme JSON files."""
    base = theme_dir or (PROJECT_ROOT / "powerbi" / "theme")
    all_results: list[ContrastResult] = []
    for fname in ("olist_light.json", "olist_dark.json", "olist_warm.json"):
        path = base / fname
        all_results.extend(check_theme_contrast(path, min_ratio=min_ratio))
    return all_results


def main() -> int:
    """CLI entry point returning 0 iff all theme text/background pairs meet >= 4.5:1."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Check WCAG >= 4.5:1 contrast on Power BI themes.")
    parser.add_argument(
        "--theme-dir",
        type=pathlib.Path,
        default=PROJECT_ROOT / "powerbi" / "theme",
        help="Directory containing olist_light.json, olist_dark.json, and olist_warm.json",
    )
    args = parser.parse_args()

    results = check_all_themes(args.theme_dir)
    failures = [r for r in results if not r.passed]
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        logger.info(
            "%s [%s] %s: %s on %s = %.2f:1",
            status,
            r.theme_file,
            r.pair_name,
            r.fg_hex,
            r.bg_hex,
            r.ratio,
        )
    if failures:
        logger.error("Theme contrast check failed on %d pair(s)", len(failures))
        return 1
    logger.info("All %d theme contrast checks passed (>= %.1f:1).", len(results), MIN_WCAG_AA_RATIO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
