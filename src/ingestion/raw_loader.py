"""Load, checksum, and mechanically type-cast the 9 Olist raw CSV datasets."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from src.logging_setup import log_event

LOGGER = logging.getLogger("retail_analytics.ingestion")

OLIST_SOURCE_URL = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
OLIST_LICENCE = "CC BY-NC-SA 4.0"


@dataclass(frozen=True)
class DatasetSpec:
    """Schema specification for one raw Olist CSV file."""

    name: str
    filename: str
    string_cols: tuple[str, ...]
    int_cols: tuple[str, ...]
    float_cols: tuple[str, ...]
    datetime_cols: tuple[str, ...]

    @property
    def expected_columns(self) -> tuple[str, ...]:
        """Return all expected columns in raw order."""
        return self.string_cols + self.int_cols + self.float_cols + self.datetime_cols


RAW_DATASETS: dict[str, DatasetSpec] = {
    "orders": DatasetSpec(
        name="orders",
        filename="olist_orders_dataset.csv",
        string_cols=("order_id", "customer_id", "order_status"),
        int_cols=(),
        float_cols=(),
        datetime_cols=(
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
    ),
    "customers": DatasetSpec(
        name="customers",
        filename="olist_customers_dataset.csv",
        string_cols=(
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
        int_cols=(),
        float_cols=(),
        datetime_cols=(),
    ),
    "order_items": DatasetSpec(
        name="order_items",
        filename="olist_order_items_dataset.csv",
        string_cols=("order_id", "product_id", "seller_id"),
        int_cols=("order_item_id",),
        float_cols=("price", "freight_value"),
        datetime_cols=("shipping_limit_date",),
    ),
    "order_payments": DatasetSpec(
        name="order_payments",
        filename="olist_order_payments_dataset.csv",
        string_cols=("order_id", "payment_type"),
        int_cols=("payment_sequential", "payment_installments"),
        float_cols=("payment_value",),
        datetime_cols=(),
    ),
    "order_reviews": DatasetSpec(
        name="order_reviews",
        filename="olist_order_reviews_dataset.csv",
        string_cols=("review_id", "order_id", "review_comment_title", "review_comment_message"),
        int_cols=("review_score",),
        float_cols=(),
        datetime_cols=("review_creation_date", "review_answer_timestamp"),
    ),
    "products": DatasetSpec(
        name="products",
        filename="olist_products_dataset.csv",
        string_cols=("product_id", "product_category_name"),
        int_cols=(
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
        ),
        float_cols=(
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        datetime_cols=(),
    ),
    "sellers": DatasetSpec(
        name="sellers",
        filename="olist_sellers_dataset.csv",
        string_cols=("seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"),
        int_cols=(),
        float_cols=(),
        datetime_cols=(),
    ),
    "geolocation": DatasetSpec(
        name="geolocation",
        filename="olist_geolocation_dataset.csv",
        string_cols=("geolocation_zip_code_prefix", "geolocation_city", "geolocation_state"),
        int_cols=(),
        float_cols=("geolocation_lat", "geolocation_lng"),
        datetime_cols=(),
    ),
    "category_translation": DatasetSpec(
        name="category_translation",
        filename="product_category_name_translation.csv",
        string_cols=("product_category_name", "product_category_name_english"),
        int_cols=(),
        float_cols=(),
        datetime_cols=(),
    ),
}


def verify_raw_files(raw_dir: Path) -> dict[str, Path]:
    """Verify all 9 required Olist CSV files exist under `raw_dir`.

    Raises FileNotFoundError listing every missing file if any are absent.
    """
    missing: list[str] = []
    paths: dict[str, Path] = {}
    for key, spec in RAW_DATASETS.items():
        candidate = raw_dir / spec.filename
        if not candidate.is_file():
            missing.append(spec.filename)
        else:
            paths[key] = candidate

    if missing:
        missing_str = ", ".join(missing)
        raise FileNotFoundError(
            f"Missing {len(missing)} of {len(RAW_DATASETS)} required raw CSV files in "
            f"{raw_dir}: {missing_str}"
        )
    return paths


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a file without modifying it."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def write_raw_manifest(
    raw_dir: Path,
    source_url: str = OLIST_SOURCE_URL,
    licence: str = OLIST_LICENCE,
) -> Path:
    """Generate `data/raw/MANIFEST.md` from the verified raw CSV files."""
    paths = verify_raw_files(raw_dir)
    recorded_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        "# Raw Dataset Manifest",
        "",
        f"- **Source URL:** {source_url}",
        f"- **Licence:** {licence}",
        f"- **Recorded At (UTC):** {recorded_at}",
        "",
        "| Dataset | File | Bytes | SHA-256 |",
        "|---|---|---:|---|",
    ]
    for key, path in paths.items():
        size_bytes = path.stat().st_size
        sha256 = compute_sha256(path)
        lines.append(f"| `{key}` | `{path.name}` | {size_bytes} | `{sha256}` |")

    manifest_path = raw_dir / "MANIFEST.md"
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log_event(LOGGER, logging.INFO, "raw_manifest_written", path=str(manifest_path))
    return manifest_path


def load_raw_as_text(file_path: Path) -> pd.DataFrame:
    """Load a raw CSV with all columns read initially as strings to preserve identifiers."""
    return pd.read_csv(file_path, dtype=str, keep_default_na=True)


def load_all_raw_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Load all 9 raw CSV tables as string-typed DataFrames."""
    paths = verify_raw_files(raw_dir)
    tables: dict[str, pd.DataFrame] = {}
    for key, path in paths.items():
        df = load_raw_as_text(path)
        tables[key] = df
        log_event(LOGGER, logging.INFO, "raw_loaded", table=key, rows=len(df), cols=len(df.columns))
    return tables


def cast_table_types(df: pd.DataFrame, spec: DatasetSpec) -> pd.DataFrame:
    """Mechanically cast raw text columns into explicit interim types (pure transform)."""
    casted = df.copy()
    for col in spec.string_cols:
        if col in casted.columns:
            casted[col] = casted[col].astype("string")
    for col in spec.int_cols:
        if col in casted.columns:
            casted[col] = pd.to_numeric(casted[col], errors="coerce").astype("Int64")
    for col in spec.float_cols:
        if col in casted.columns:
            casted[col] = pd.to_numeric(casted[col], errors="coerce").astype("float64")
    for col in spec.datetime_cols:
        if col in casted.columns:
            casted[col] = pd.to_datetime(casted[col], errors="coerce")
    return casted


def parse_raw_to_interim(raw_tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Cast all raw string DataFrames to typed interim DataFrames."""
    interim: dict[str, pd.DataFrame] = {}
    for key, spec in RAW_DATASETS.items():
        if key not in raw_tables:
            raise KeyError(f"Missing expected table in raw_tables: {key}")
        interim[key] = cast_table_types(raw_tables[key], spec)
    return interim


def save_interim_tables(interim_tables: dict[str, pd.DataFrame], interim_dir: Path) -> list[Path]:
    """Persist typed interim tables as deterministic UTF-8 CSVs."""
    interim_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for key, df in interim_tables.items():
        out_path = interim_dir / f"{key}.csv"
        df.to_csv(out_path, index=False, lineterminator="\n")
        written.append(out_path)
        log_event(
            LOGGER, logging.INFO, "interim_saved", table=key, rows=len(df), path=str(out_path)
        )
    return written


def load_interim_tables(interim_dir: Path) -> dict[str, pd.DataFrame]:
    """Load all 9 interim CSVs with explicit dtypes, preserving string identifiers."""
    missing: list[str] = []
    paths: dict[str, Path] = {}
    for key in RAW_DATASETS:
        candidate = interim_dir / f"{key}.csv"
        if not candidate.is_file():
            missing.append(candidate.name)
        else:
            paths[key] = candidate

    if missing:
        missing_str = ", ".join(missing)
        raise FileNotFoundError(
            f"Missing {len(missing)} of {len(RAW_DATASETS)} interim CSV files in "
            f"{interim_dir}: {missing_str}. Run '--stage ingest' first."
        )

    tables: dict[str, pd.DataFrame] = {}
    for key, spec in RAW_DATASETS.items():
        raw_df = load_raw_as_text(paths[key])
        tables[key] = cast_table_types(raw_df, spec)
        log_event(LOGGER, logging.INFO, "interim_loaded", table=key, rows=len(tables[key]))
    return tables
