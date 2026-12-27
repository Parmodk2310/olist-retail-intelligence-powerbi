"""Unit tests for M3 cleaning rules, Pandera validation, and pipeline idempotency."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.cleaning.cleaner import (
    clean_all_tables,
    cleaning_log_to_dataframe,
    load_processed_tables,
)
from src.ingestion.raw_loader import RAW_DATASETS, compute_sha256, parse_raw_to_interim
from src.pipeline import main
from src.validation.schemas import SchemaValidationError, validate_processed_tables
from tests.unit.test_ingestion_and_dq import _sample_raw_tables


def _sample_interim_with_anomalies() -> dict[str, pd.DataFrame]:
    """Extend base synthetic raw tables with M3 edge cases and parse to interim."""
    raw = _sample_raw_tables()
    raw["orders"] = pd.concat(
        [
            raw["orders"],
            pd.DataFrame(
                {
                    "order_id": ["o4"],
                    "customer_id": ["c4"],
                    "order_status": ["delivered"],
                    "order_purchase_timestamp": ["2016-10-10 10:00:00"],
                    "order_approved_at": ["2016-10-10 10:15:00"],
                    "order_delivered_carrier_date": ["2016-10-11 09:00:00"],
                    "order_delivered_customer_date": [None],  # delivered with null dt
                    "order_estimated_delivery_date": ["2016-10-20 00:00:00"],
                }
            ),
        ],
        ignore_index=True,
    )
    raw["customers"] = pd.concat(
        [
            raw["customers"],
            pd.DataFrame(
                {
                    "customer_id": ["c4"],
                    "customer_unique_id": ["u4"],
                    "customer_zip_code_prefix": ["01002"],
                    "customer_city": ["  São Paulo  "],
                    "customer_state": ["sp"],
                }
            ),
        ],
        ignore_index=True,
    )
    raw["products"] = pd.concat(
        [
            raw["products"],
            pd.DataFrame(
                {
                    "product_id": ["p3"],
                    "product_category_name": ["pc_gamer"],  # untranslated category
                    "product_name_lenght": ["10"],
                    "product_description_lenght": ["50"],
                    "product_photos_qty": ["1"],
                    "product_weight_g": ["0"],  # non-positive dimension
                    "product_length_cm": ["10"],
                    "product_height_cm": ["10"],
                    "product_width_cm": ["10"],
                }
            ),
        ],
        ignore_index=True,
    )
    raw["order_payments"] = pd.concat(
        [
            raw["order_payments"],
            pd.DataFrame(
                {
                    "order_id": ["o4"],
                    "payment_sequential": ["1"],
                    "payment_type": ["credit_card"],
                    "payment_installments": ["0"],
                    "payment_value": ["50.00"],
                }
            ),
        ],
        ignore_index=True,
    )
    raw["geolocation"] = pd.concat(
        [
            raw["geolocation"],
            pd.DataFrame(
                {
                    "geolocation_zip_code_prefix": ["01001", "01001"],
                    "geolocation_lat": ["-23.55", "45.0"],  # 1 exact dup + 1 out-of-bounds
                    "geolocation_lng": ["-46.63", "-10.0"],
                    "geolocation_city": ["sao paulo", "lisboa"],
                    "geolocation_state": ["SP", "SP"],
                }
            ),
        ],
        ignore_index=True,
    )
    return parse_raw_to_interim(raw)


def test_clean_all_tables_and_pandera_validation() -> None:
    """Cleaning rules flag anomalies, preserve raw values, and pass Pandera schemas."""
    interim = _sample_interim_with_anomalies()
    cleaned, rules = clean_all_tables(interim)
    log_df = cleaning_log_to_dataframe(rules)

    validated = validate_processed_tables(cleaned, cleaning_log=log_df)
    assert set(validated.keys()) == set(RAW_DATASETS.keys())

    orders = validated["orders"].set_index("order_id")
    assert bool(orders.loc["o1", "is_revenue_order"]) is True
    assert bool(orders.loc["o2", "is_revenue_order"]) is False
    assert bool(orders.loc["o3", "has_date_anomaly"]) is True
    assert bool(orders.loc["o4", "has_date_anomaly"]) is True
    assert bool(orders.loc["o4", "is_analysis_window"]) is False
    assert bool(orders.loc["o1", "is_analysis_window"]) is True

    customers = validated["customers"].set_index("customer_id")
    assert customers.loc["c4", "customer_city_normalized"] == "sao paulo"
    assert customers.loc["c4", "customer_state"] == "SP"
    assert customers.loc["c4", "customer_zip_code_prefix"] == "01002"

    products = validated["products"].set_index("product_id")
    assert "product_name_length" in products.columns
    assert "product_description_length" in products.columns
    assert products.loc["p1", "product_category_name_english"] == "health_beauty"
    assert products.loc["p2", "product_category_name_english"] == "uncategorized"
    assert bool(products.loc["p2", "is_category_missing"]) is True
    assert products.loc["p3", "product_category_name_english"] == "uncategorized"
    assert bool(products.loc["p3", "is_category_untranslated"]) is True
    assert bool(products.loc["p3", "has_nonpositive_dimensions"]) is True

    reviews = validated["order_reviews"]
    latest_o1 = reviews.loc[(reviews["order_id"] == "o1") & reviews["is_latest_order_review"]]
    assert latest_o1["review_id"].tolist() == ["r2"]

    geo = validated["geolocation"]
    assert len(geo) == 3  # 1 exact duplicate dropped from 4 rows
    assert int(geo["is_out_of_brazil_bounds"].sum()) == 1

    rule_ids = set(log_df["rule_id"].tolist())
    assert {"CLN-ORD-01", "CLN-PROD-02", "CLN-REV-02", "CLN-GEO-01"}.issubset(rule_ids)


def test_validate_processed_tables_raises_with_summary_on_bad_data() -> None:
    """Pandera validation raises SchemaValidationError with readable summary on failure."""
    interim = _sample_interim_with_anomalies()
    cleaned, rules = clean_all_tables(interim)
    cleaned["orders"].loc[0, "order_status"] = "invalid_status"
    cleaned["order_reviews"].loc[0, "review_score"] = 99

    with pytest.raises(SchemaValidationError, match=r"orders.*order_reviews"):
        validate_processed_tables(cleaned, cleaning_log=cleaning_log_to_dataframe(rules))


def test_pipeline_all_is_idempotent_and_leaves_raw_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Running `pipeline run --stage all` twice yields identical outputs and raw hashes."""
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_tables = _sample_raw_tables()
    for key, spec in RAW_DATASETS.items():
        raw_tables[key].to_csv(raw_dir / spec.filename, index=False, lineterminator="\n")

    raw_hashes_before = {
        spec.filename: compute_sha256(raw_dir / spec.filename) for spec in RAW_DATASETS.values()
    }

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DOCS_DIR", str(tmp_path / "docs"))
    from src.config import get_settings

    get_settings.cache_clear()
    assert main(["run", "--stage", "ingest"]) == 0
    assert main(["run", "--stage", "clean"]) == 0

    processed_dir = tmp_path / "processed"
    first_hashes = {p.name: compute_sha256(p) for p in sorted(processed_dir.glob("*.csv"))}
    assert "cleaning_log.csv" in first_hashes

    assert main(["run", "--stage", "ingest"]) == 0
    assert main(["run", "--stage", "clean"]) == 0
    second_hashes = {p.name: compute_sha256(p) for p in sorted(processed_dir.glob("*.csv"))}
    raw_hashes_after = {
        spec.filename: compute_sha256(raw_dir / spec.filename) for spec in RAW_DATASETS.values()
    }

    assert first_hashes == second_hashes
    assert raw_hashes_before == raw_hashes_after

    loaded_processed = load_processed_tables(processed_dir)
    assert loaded_processed["customers"]["customer_zip_code_prefix"].tolist() == [
        "01001",
        "01001",
        "99999",
    ]
