"""Unit tests for M2 raw ingestion, manifest generation, and DQ01-DQ20 profiler."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.ingestion.raw_loader import (
    RAW_DATASETS,
    compute_sha256,
    load_all_raw_tables,
    load_raw_as_text,
    parse_raw_to_interim,
    verify_raw_files,
    write_raw_manifest,
)
from src.pipeline import main
from src.validation.quality_report import (
    generate_data_quality_report,
    run_quality_checks,
)


def _sample_raw_tables() -> dict[str, pd.DataFrame]:
    """Build minimal synthetic DataFrames for unit-testing M2 logic only."""
    return {
        "orders": pd.DataFrame(
            {
                "order_id": ["o1", "o2", "o3"],
                "customer_id": ["c1", "c2", "c3"],
                "order_status": ["delivered", "canceled", "delivered"],
                "order_purchase_timestamp": [
                    "2018-01-10 10:00:00",
                    "2018-01-11 10:00:00",
                    "2018-02-05 12:00:00",
                ],
                "order_approved_at": [
                    "2018-01-10 10:30:00",
                    "2018-01-11 10:15:00",
                    "2018-02-05 12:15:00",
                ],
                "order_delivered_carrier_date": [
                    "2018-01-11 09:00:00",
                    None,
                    "2018-02-06 09:00:00",
                ],
                "order_delivered_customer_date": [
                    "2018-01-15 15:00:00",
                    None,
                    "2018-02-04 12:00:00",  # intentional date anomaly (delivered < purchase)
                ],
                "order_estimated_delivery_date": [
                    "2018-01-20 00:00:00",
                    "2018-01-22 00:00:00",
                    "2018-02-15 00:00:00",
                ],
            }
        ),
        "customers": pd.DataFrame(
            {
                "customer_id": ["c1", "c2", "c3"],
                "customer_unique_id": ["u1", "u2", "u1"],
                "customer_zip_code_prefix": ["01001", "01001", "99999"],
                "customer_city": ["sao paulo", "São Paulo", "curitiba"],
                "customer_state": ["SP", "SP", "PR"],
            }
        ),
        "order_items": pd.DataFrame(
            {
                "order_id": ["o1", "o2", "o3"],
                "order_item_id": ["1", "1", "1"],
                "product_id": ["p1", "p2", "p_orphan"],
                "seller_id": ["s1", "s1", "s1"],
                "shipping_limit_date": [
                    "2018-01-12 00:00:00",
                    "2018-01-13 00:00:00",
                    "2018-02-07 00:00:00",
                ],
                "price": ["100.00", "50.00", "200.00"],
                "freight_value": ["15.00", "10.00", "20.00"],
            }
        ),
        "order_payments": pd.DataFrame(
            {
                "order_id": ["o1", "o1", "o3"],
                "payment_sequential": ["1", "2", "1"],
                "payment_type": ["credit_card", "voucher", "boleto"],
                "payment_installments": ["2", "1", "1"],
                "payment_value": ["100.00", "15.00", "220.00"],
            }
        ),
        "order_reviews": pd.DataFrame(
            {
                "review_id": ["r1", "r2", "r2"],
                "order_id": ["o1", "o1", "o3"],
                "review_score": ["5", "4", "1"],
                "review_comment_title": [None, "Bom", None],
                "review_comment_message": [None, "Chegou rapido", "Atrasou"],
                "review_creation_date": [
                    "2018-01-16 00:00:00",
                    "2018-01-17 00:00:00",
                    "2018-02-10 00:00:00",
                ],
                "review_answer_timestamp": [
                    "2018-01-16 12:00:00",
                    "2018-01-17 12:00:00",
                    "2018-02-11 12:00:00",
                ],
            }
        ),
        "products": pd.DataFrame(
            {
                "product_id": ["p1", "p2"],
                "product_category_name": ["beleza_saude", None],
                "product_name_lenght": ["20", "15"],
                "product_description_lenght": ["100", "80"],
                "product_photos_qty": ["2", "1"],
                "product_weight_g": ["500", "300"],
                "product_length_cm": ["20", "10"],
                "product_height_cm": ["10", "10"],
                "product_width_cm": ["15", "10"],
            }
        ),
        "sellers": pd.DataFrame(
            {
                "seller_id": ["s1"],
                "seller_zip_code_prefix": ["01001"],
                "seller_city": ["sao paulo"],
                "seller_state": ["SP"],
            }
        ),
        "geolocation": pd.DataFrame(
            {
                "geolocation_zip_code_prefix": ["01001", "01001"],
                "geolocation_lat": ["-23.55", "-23.56"],
                "geolocation_lng": ["-46.63", "-46.64"],
                "geolocation_city": ["sao paulo", "são paulo"],
                "geolocation_state": ["SP", "SP"],
            }
        ),
        "category_translation": pd.DataFrame(
            {
                "product_category_name": ["beleza_saude"],
                "product_category_name_english": ["health_beauty"],
            }
        ),
    }


def test_verify_raw_files_fails_loudly_when_missing(tmp_path: Path) -> None:
    """Missing raw files raise FileNotFoundError listing the absent filenames."""
    with pytest.raises(FileNotFoundError, match=r"olist_orders_dataset\.csv"):
        verify_raw_files(tmp_path)


def test_load_preserves_leading_zero_zip_and_writes_manifest(tmp_path: Path) -> None:
    """Raw text loading preserves leading-zero zip prefixes and writes SHA-256 manifest."""
    tables = _sample_raw_tables()
    for key, spec in RAW_DATASETS.items():
        tables[key].to_csv(tmp_path / spec.filename, index=False)

    manifest = write_raw_manifest(tmp_path)
    assert manifest.exists()
    manifest_text = manifest.read_text(encoding="utf-8")
    orders_sha = compute_sha256(tmp_path / "olist_orders_dataset.csv")
    assert orders_sha in manifest_text

    customers_raw = load_raw_as_text(tmp_path / "olist_customers_dataset.csv")
    assert customers_raw["customer_zip_code_prefix"].tolist() == ["01001", "01001", "99999"]

    loaded = load_all_raw_tables(tmp_path)
    interim = parse_raw_to_interim(loaded)
    assert pd.api.types.is_datetime64_any_dtype(interim["orders"]["order_purchase_timestamp"])
    assert str(interim["customers"]["customer_zip_code_prefix"].dtype) == "string"


def test_quality_checks_cover_dq01_to_dq20(tmp_path: Path) -> None:
    """Profiler runs DQ01-DQ20 and flags seeded anomalies into markdown report."""
    raw_tables = _sample_raw_tables()
    for key, spec in RAW_DATASETS.items():
        raw_tables[key].to_csv(tmp_path / spec.filename, index=False)

    loaded = load_all_raw_tables(tmp_path)
    interim = parse_raw_to_interim(loaded)
    results, _ = run_quality_checks(loaded, interim)
    check_ids = {item.check_id for item in results}

    for num in range(1, 21):
        assert f"DQ{num:02d}" in check_ids

    by_id: dict[str, list[int]] = {}
    for item in results:
        by_id.setdefault(item.check_id, []).append(item.rows_affected)

    assert any(count > 0 for count in by_id["DQ06"])  # p_orphan item->product
    assert any(count > 0 for count in by_id["DQ09"])  # delivered < purchase
    assert any(count > 0 for count in by_id["DQ13"])  # null product category

    report_path = generate_data_quality_report(loaded, interim, tmp_path / "data_quality_report.md")
    text = report_path.read_text(encoding="utf-8")
    assert "DQ01" in text
    assert "DQ20" in text


def test_cli_returns_nonzero_when_raw_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CLI ingest exits with code 1 when data/raw is missing CSVs."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from src.config import get_settings

    get_settings.cache_clear()
    exit_code = main(["run", "--stage", "ingest"])
    assert exit_code == 1
