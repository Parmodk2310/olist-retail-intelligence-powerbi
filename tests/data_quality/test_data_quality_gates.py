"""Data-quality gate tests on the committed synthetic fixture and full processed data."""

from __future__ import annotations

import re

import pytest

from src.cleaning.cleaner import (
    clean_all_tables,
    cleaning_log_to_dataframe,
    load_processed_tables,
)
from src.config import PROJECT_ROOT, get_settings
from src.ingestion.raw_loader import load_all_raw_tables, parse_raw_to_interim
from src.validation.constants import (
    ACCEPTED_ORDER_STATUSES,
    ACCEPTED_PAYMENT_TYPES,
    BRAZIL_STATE_CODES,
)
from src.validation.schemas import validate_processed_tables

FIXTURE_RAW_DIR = PROJECT_ROOT / "tests" / "fixtures" / "olist_sample"


def test_fixture_passes_cleaning_and_all_dq_invariants() -> None:
    """Committed fixture passes cleaning, Pandera validation, and hand-verified DQ assertions."""
    raw = load_all_raw_tables(FIXTURE_RAW_DIR)
    interim = parse_raw_to_interim(raw)
    cleaned, rules = clean_all_tables(interim)
    log_df = cleaning_log_to_dataframe(rules)
    validated = validate_processed_tables(cleaned, cleaning_log=log_df)

    # Exact duplicate in geolocation dropped (3 -> 2)
    assert len(validated["geolocation"]) == 2
    # Null + untranslated categories mapped to 'uncategorized'
    prods = validated["products"].set_index("product_id")
    assert prods.loc["p2", "product_category_name_english"] == "uncategorized"
    assert prods.loc["p3", "product_category_name_english"] == "uncategorized"
    # Multi-review order o1 selects r2 (latest)
    reviews = validated["order_reviews"]
    assert reviews.loc[
        (reviews["order_id"] == "o1") & reviews["is_latest_order_review"], "review_id"
    ].tolist() == ["r2"]
    # Zero nulls on primary keys and accepted categorical domains
    assert validated["orders"]["order_status"].isin(ACCEPTED_ORDER_STATUSES).all()
    assert validated["order_payments"]["payment_type"].isin(ACCEPTED_PAYMENT_TYPES).all()
    assert validated["customers"]["customer_state"].isin(BRAZIL_STATE_CODES).all()


@pytest.mark.requires_full_data
def test_full_processed_data_passes_pandera_and_null_thresholds() -> None:
    """Full `data/processed/` tables pass Pandera schemas and null/domain thresholds."""
    settings = get_settings()
    processed = load_processed_tables(settings.processed_dir)
    validated = validate_processed_tables(processed)
    assert len(validated["orders"]) == 99441
    assert len(validated["geolocation"]) == 738332
    assert validated["orders"]["order_purchase_timestamp"].isna().sum() == 0


def test_no_hardcoded_secrets_in_source_or_sql() -> None:
    """Repository source and SQL files must never contain hardcoded credentials."""
    suspicious = re.compile(
        r"(pgpassword\s*=\s*['\"][^'\"]+['\"]|kaggle_key\s*=\s*['\"][^'\"]+['\"])", re.IGNORECASE
    )
    for root in (PROJECT_ROOT / "src", PROJECT_ROOT / "sql"):
        for file_path in root.rglob("*"):
            if file_path.is_file() and file_path.suffix in {".py", ".sql"}:
                content = file_path.read_text(encoding="utf-8")
                assert not suspicious.search(content), f"Potential credential in {file_path}"
