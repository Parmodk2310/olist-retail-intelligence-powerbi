"""Pure cleaning functions and logged rule registry (Milestone M3).

Every cleaning action defaults to flagging rather than dropping rows, and emits a
structured `CleaningRuleRecord` written to `data/processed/cleaning_log.csv`.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

from src.ingestion.raw_loader import RAW_DATASETS, load_raw_as_text
from src.logging_setup import log_event
from src.validation.constants import (
    ANALYSIS_WINDOW_END,
    ANALYSIS_WINDOW_START,
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LNG_MAX,
    BRAZIL_LNG_MIN,
    DENSE_WINDOW_END,
    DENSE_WINDOW_START,
    EXCLUDED_REVENUE_STATUSES,
    normalize_city_series,
)

LOGGER = logging.getLogger("retail_analytics.cleaning")

CleaningAction = Literal["flag", "fix", "drop"]


@dataclass(frozen=True)
class CleaningRuleRecord:
    """Single logged cleaning rule matching `docs/DATA_QUALITY_PLAN.md`."""

    rule_id: str
    table: str
    description: str
    rows_affected: int
    action: CleaningAction
    rationale: str


def _strip_string_series(series: pd.Series) -> pd.Series:
    """Trim outer whitespace on a nullable string Series without touching NA."""
    return series.astype("string").str.strip()


def _blank_to_na(series: pd.Series) -> pd.Series:
    """Trim whitespace and convert empty strings to pd.NA."""
    stripped = _strip_string_series(series)
    return stripped.mask(stripped == "", pd.NA).astype("string")


def _clean_orders(orders: pd.DataFrame) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Clean orders and derive D-02/D-08/DQ09 flags without dropping rows."""
    df = orders.copy()
    df["order_status"] = _strip_string_series(df["order_status"])

    p_ts = df["order_purchase_timestamp"]
    a_ts = df["order_approved_at"]
    c_ts = df["order_delivered_carrier_date"]
    d_ts = df["order_delivered_customer_date"]
    e_ts = df["order_estimated_delivery_date"]

    df["is_revenue_order"] = (~df["order_status"].isin(EXCLUDED_REVENUE_STATUSES)).astype(bool)
    df["is_delivered"] = (df["order_status"] == "delivered").astype(bool)
    df["is_valid_delivery_duration"] = (df["is_delivered"] & d_ts.notna() & (d_ts >= p_ts)).astype(
        bool
    )

    date_anomaly = (
        (a_ts < p_ts).fillna(False)
        | (c_ts < a_ts).fillna(False)
        | (d_ts < c_ts).fillna(False)
        | (d_ts < p_ts).fillna(False)
        | (e_ts < p_ts).fillna(False)
        | (df["is_delivered"] & d_ts.isna())
        | (~df["is_delivered"] & d_ts.notna())
    )
    df["has_date_anomaly"] = date_anomaly.astype(bool)

    purchase_ym = p_ts.dt.strftime("%Y-%m")
    df["is_analysis_window"] = (
        (purchase_ym >= ANALYSIS_WINDOW_START) & (purchase_ym <= ANALYSIS_WINDOW_END)
    ).astype(bool)
    df["is_dense_month"] = (
        (purchase_ym >= DENSE_WINDOW_START) & (purchase_ym <= DENSE_WINDOW_END)
    ).astype(bool)

    rules = [
        CleaningRuleRecord(
            rule_id="CLN-ORD-01",
            table="orders",
            description="Flag non-revenue orders (is_revenue_order=False for canceled/unavailable)",
            rows_affected=int((~df["is_revenue_order"]).sum()),
            action="flag",
            rationale="Implement D-02 revenue status filter without deleting canceled orders.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-ORD-02",
            table="orders",
            description=(
                "Flag delivered orders missing or invalid delivery duration "
                "(is_delivered and is_valid_delivery_duration)"
            ),
            rows_affected=int((df["is_delivered"] & ~df["is_valid_delivery_duration"]).sum()),
            action="flag",
            rationale="Exclude null or negative delivery durations from delivery KPIs (DQ09).",
        ),
        CleaningRuleRecord(
            rule_id="CLN-ORD-03",
            table="orders",
            description="Flag orders with timestamp sequence or status-date anomalies (DQ09)",
            rows_affected=int(df["has_date_anomaly"].sum()),
            action="flag",
            rationale="Preserve raw timestamps for audit while flagging anomalous orders.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-ORD-04",
            table="orders",
            description=(
                "Flag orders outside default analysis window 2017-01..2018-08 "
                "(is_analysis_window, is_dense_month)"
            ),
            rows_affected=int((~df["is_analysis_window"]).sum()),
            action="flag",
            rationale="Implement D-08 so sparse edge months are flagged rather than dropped.",
        ),
    ]
    return df, rules


def _clean_party_location(
    df_in: pd.DataFrame,
    *,
    table_name: str,
    rule_id: str,
    prefix: str,
) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Shared cleaner for customers and sellers zip/city/state fields."""
    df = df_in.copy()
    zip_col = f"{prefix}_zip_code_prefix"
    city_col = f"{prefix}_city"
    state_col = f"{prefix}_state"
    norm_col = f"{prefix}_city_normalized"

    raw_city = df[city_col].astype("string")
    df[zip_col] = _strip_string_series(df[zip_col]).str.zfill(5)
    df[state_col] = _strip_string_series(df[state_col]).str.upper()
    df[norm_col] = normalize_city_series(raw_city)

    changed_rows = int((raw_city.fillna("") != df[norm_col].fillna("")).sum())
    rules = [
        CleaningRuleRecord(
            rule_id=rule_id,
            table=table_name,
            description=(
                f"Zero-pad 5-char {zip_col}, uppercase {state_col}, "
                f"and add normalized {norm_col} while preserving {city_col}"
            ),
            rows_affected=changed_rows,
            action="fix",
            rationale="Implement DQ20 city normalization and protect leading-zero zip prefixes.",
        )
    ]
    return df, rules


def _clean_products(
    products: pd.DataFrame,
    category_translation: pd.DataFrame,
) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Fix column typos, map null/untranslated categories, and flag dimension anomalies."""
    df = products.copy().rename(
        columns={
            "product_name_lenght": "product_name_length",
            "product_description_lenght": "product_description_length",
        }
    )

    df["product_category_name"] = _blank_to_na(df["product_category_name"])
    trans_map = dict(
        zip(
            _strip_string_series(category_translation["product_category_name"]),
            _strip_string_series(category_translation["product_category_name_english"]),
            strict=True,
        )
    )

    is_missing_cat = df["product_category_name"].isna()
    translated = df["product_category_name"].map(trans_map)
    is_untranslated_cat = (~is_missing_cat) & translated.isna()

    df["is_category_missing"] = is_missing_cat.astype(bool)
    df["is_category_untranslated"] = is_untranslated_cat.astype(bool)
    df["product_category_name_english"] = translated.fillna("uncategorized").astype("string")

    dim_cols = [
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]
    missing_dims = df[dim_cols].isna().any(axis=1)
    nonpositive_dims = (df[dim_cols] <= 0).fillna(False).any(axis=1)
    df["has_missing_dimensions"] = missing_dims.astype(bool)
    df["has_nonpositive_dimensions"] = nonpositive_dims.astype(bool)

    rules = [
        CleaningRuleRecord(
            rule_id="CLN-PROD-01",
            table="products",
            description="Rename typo columns product_name_lenght/product_description_lenght",
            rows_affected=len(df),
            action="fix",
            rationale="Standardize spelling in processed/warehouse layers per DATA_DICTIONARY.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-PROD-02",
            table="products",
            description=(
                "Map null and untranslated categories explicitly to 'uncategorized' "
                "and flag is_category_missing / is_category_untranslated"
            ),
            rows_affected=int((is_missing_cat | is_untranslated_cat).sum()),
            action="fix",
            rationale="Avoid silent nulls in dim_product per DQ13 and ARCHITECTURE.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-PROD-03",
            table="products",
            description="Flag products with missing or non-positive weight/dimensions",
            rows_affected=int((missing_dims | nonpositive_dims).sum()),
            action="flag",
            rationale="Preserve product rows while flagging DQ07/DQ11 physical-dimension flaws.",
        ),
    ]
    return df, rules


def _clean_order_items(
    items: pd.DataFrame,
    valid_orders: set[str],
    valid_products: set[str],
    valid_sellers: set[str],
) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Flag price/freight range anomalies and FK orphan rows on order_items."""
    df = items.copy()
    df["has_nonpositive_price"] = (df["price"] <= 0).fillna(True).astype(bool)
    df["has_negative_freight"] = (df["freight_value"] < 0).fillna(True).astype(bool)
    df["is_orphan_order"] = (~df["order_id"].isin(valid_orders)).astype(bool)
    df["is_orphan_product"] = (~df["product_id"].isin(valid_products)).astype(bool)
    df["is_orphan_seller"] = (~df["seller_id"].isin(valid_sellers)).astype(bool)

    range_affected = int((df["has_nonpositive_price"] | df["has_negative_freight"]).sum())
    orphan_affected = int(
        (df["is_orphan_order"] | df["is_orphan_product"] | df["is_orphan_seller"]).sum()
    )
    rules = [
        CleaningRuleRecord(
            rule_id="CLN-ITEM-01",
            table="order_items",
            description="Flag items with price <= 0 or freight_value < 0",
            rows_affected=range_affected,
            action="flag",
            rationale="Flag DQ11 numeric anomalies without altering monetary amounts.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-ITEM-02",
            table="order_items",
            description="Flag orphan order_items missing parent order, product, or seller",
            rows_affected=orphan_affected,
            action="flag",
            rationale="Guard warehouse FK loads per DQ06.",
        ),
    ]
    return df, rules


def _clean_order_payments(
    payments: pd.DataFrame,
    valid_orders: set[str],
) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Flag payment range/type anomalies and orphan order links."""
    df = payments.copy()
    df["payment_type"] = _strip_string_series(df["payment_type"])
    df["has_zero_installments"] = (df["payment_installments"] < 1).fillna(True).astype(bool)
    df["has_negative_value"] = (df["payment_value"] < 0).fillna(True).astype(bool)
    df["is_not_defined_payment"] = (df["payment_type"] == "not_defined").astype(bool)
    df["is_orphan_order"] = (~df["order_id"].isin(valid_orders)).astype(bool)

    anomaly_rows = int(
        (
            df["has_zero_installments"] | df["has_negative_value"] | df["is_not_defined_payment"]
        ).sum()
    )
    rules = [
        CleaningRuleRecord(
            rule_id="CLN-PAY-01",
            table="order_payments",
            description=(
                "Flag payment rows with installments < 1, value < 0, or type 'not_defined'"
            ),
            rows_affected=anomaly_rows,
            action="flag",
            rationale="Preserve raw payment totals (D-05) while flagging DQ11/DQ12 anomalies.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-PAY-02",
            table="order_payments",
            description="Flag orphan order_payments missing parent order",
            rows_affected=int(df["is_orphan_order"].sum()),
            action="flag",
            rationale="Guard warehouse FK loads per DQ06.",
        ),
    ]
    return df, rules


def _clean_order_reviews(
    reviews: pd.DataFrame,
    valid_orders: set[str],
) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Trim comment fields and add deterministic D-06 latest-review flags."""
    df = reviews.copy()
    raw_title = df["review_comment_title"].astype("string")
    raw_msg = df["review_comment_message"].astype("string")
    df["review_comment_title"] = _blank_to_na(raw_title)
    df["review_comment_message"] = _blank_to_na(raw_msg)
    title_changed = raw_title.fillna("") != df["review_comment_title"].fillna("")
    msg_changed = raw_msg.fillna("") != df["review_comment_message"].fillna("")
    comment_fix_count = int((title_changed | msg_changed).sum())

    df["is_duplicate_review_id"] = df["review_id"].duplicated(keep=False).astype(bool)
    df["is_multi_review_order"] = df["order_id"].duplicated(keep=False).astype(bool)
    df["has_comment"] = (
        df["review_comment_title"].notna() | df["review_comment_message"].notna()
    ).astype(bool)
    df["is_orphan_order"] = (~df["order_id"].isin(valid_orders)).astype(bool)

    # Deterministic D-06 order-level selection without altering original row order
    ranked = df.sort_values(
        by=["order_id", "review_answer_timestamp", "review_creation_date", "review_id"],
        ascending=[True, False, False, True],
        kind="mergesort",
    )
    latest_idx = ranked.drop_duplicates(subset=["order_id"], keep="first").index
    df["is_latest_order_review"] = df.index.isin(latest_idx)

    flagged_rows = int(
        (df["is_duplicate_review_id"] | df["is_multi_review_order"] | df["is_orphan_order"]).sum()
    )
    rules = [
        CleaningRuleRecord(
            rule_id="CLN-REV-01",
            table="order_reviews",
            description="Trim comment whitespace and convert empty strings to null",
            rows_affected=comment_fix_count,
            action="fix",
            rationale="Normalize blank review comments consistently before SQL/Power BI.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-REV-02",
            table="order_reviews",
            description=(
                "Flag duplicate review_id, multi-review orders, orphan orders, has_comment, "
                "and D-06 is_latest_order_review"
            ),
            rows_affected=flagged_rows,
            action="flag",
            rationale=(
                "Apply D-06: keep all rows in fact_reviews and select latest review per order "
                "deterministically."
            ),
        ),
    ]
    return df, rules


def _clean_geolocation(geo: pd.DataFrame) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Deduplicate exact rows, normalize cities, and flag coordinates outside Brazil bounds."""
    before = len(geo)
    df = geo.drop_duplicates(keep="first").reset_index(drop=True).copy()
    dropped = before - len(df)

    raw_city = df["geolocation_city"].astype("string")
    df["geolocation_zip_code_prefix"] = _strip_string_series(
        df["geolocation_zip_code_prefix"]
    ).str.zfill(5)
    df["geolocation_state"] = _strip_string_series(df["geolocation_state"]).str.upper()
    df["geolocation_city_normalized"] = normalize_city_series(raw_city)
    city_changed = int((raw_city.fillna("") != df["geolocation_city_normalized"].fillna("")).sum())

    out_of_bounds = (
        (df["geolocation_lat"] < BRAZIL_LAT_MIN)
        | (df["geolocation_lat"] > BRAZIL_LAT_MAX)
        | (df["geolocation_lng"] < BRAZIL_LNG_MIN)
        | (df["geolocation_lng"] > BRAZIL_LNG_MAX)
    ).fillna(True)
    df["is_out_of_brazil_bounds"] = out_of_bounds.astype(bool)

    rules = [
        CleaningRuleRecord(
            rule_id="CLN-GEO-01",
            table="geolocation",
            description="Drop exact duplicate geolocation rows across all 5 raw columns",
            rows_affected=dropped,
            action="drop",
            rationale="Safe lossless deduplication per DQ08; preserves distinct coords/cities.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-GEO-02",
            table="geolocation",
            description="Flag geolocation rows outside Brazil latitude/longitude bounding box",
            rows_affected=int(df["is_out_of_brazil_bounds"].sum()),
            action="flag",
            rationale="Apply D-07/DQ14: exclude out-of-bounds points when computing medians.",
        ),
        CleaningRuleRecord(
            rule_id="CLN-GEO-03",
            table="geolocation",
            description="Normalize geolocation_city_normalized while preserving geolocation_city",
            rows_affected=city_changed,
            action="fix",
            rationale="Enable consistent mode city selection per zip prefix in dim_geography.",
        ),
    ]
    return df, rules


def _clean_category_translation(
    trans: pd.DataFrame,
) -> tuple[pd.DataFrame, list[CleaningRuleRecord]]:
    """Trim whitespace on category translation keys and English labels."""
    df = trans.copy()
    orig_pt = df["product_category_name"].astype("string")
    orig_en = df["product_category_name_english"].astype("string")
    df["product_category_name"] = _strip_string_series(orig_pt)
    df["product_category_name_english"] = _strip_string_series(orig_en)
    changed = int(
        (
            (orig_pt.fillna("") != df["product_category_name"].fillna(""))
            | (orig_en.fillna("") != df["product_category_name_english"].fillna(""))
        ).sum()
    )
    rules = [
        CleaningRuleRecord(
            rule_id="CLN-CAT-01",
            table="category_translation",
            description="Trim whitespace on category translation names",
            rows_affected=changed,
            action="fix",
            rationale="Ensure clean joins against products.product_category_name.",
        )
    ]
    return df, rules


def clean_all_tables(
    interim_tables: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], list[CleaningRuleRecord]]:
    """Apply all deterministic M3 cleaning rules across all 9 interim tables."""
    for key in RAW_DATASETS:
        if key not in interim_tables:
            raise KeyError(f"Missing expected interim table: {key}")

    rules: list[CleaningRuleRecord] = []
    cleaned: dict[str, pd.DataFrame] = {}

    cleaned["orders"], ord_rules = _clean_orders(interim_tables["orders"])
    rules.extend(ord_rules)

    cleaned["customers"], cust_rules = _clean_party_location(
        interim_tables["customers"],
        table_name="customers",
        rule_id="CLN-CUST-01",
        prefix="customer",
    )
    rules.extend(cust_rules)

    cleaned["sellers"], sell_rules = _clean_party_location(
        interim_tables["sellers"],
        table_name="sellers",
        rule_id="CLN-SELL-01",
        prefix="seller",
    )
    rules.extend(sell_rules)

    cleaned["category_translation"], cat_rules = _clean_category_translation(
        interim_tables["category_translation"]
    )
    rules.extend(cat_rules)

    cleaned["products"], prod_rules = _clean_products(
        interim_tables["products"], cleaned["category_translation"]
    )
    rules.extend(prod_rules)

    valid_orders = set(cleaned["orders"]["order_id"].dropna().tolist())
    valid_products = set(cleaned["products"]["product_id"].dropna().tolist())
    valid_sellers = set(cleaned["sellers"]["seller_id"].dropna().tolist())

    cleaned["order_items"], item_rules = _clean_order_items(
        interim_tables["order_items"], valid_orders, valid_products, valid_sellers
    )
    rules.extend(item_rules)

    cleaned["order_payments"], pay_rules = _clean_order_payments(
        interim_tables["order_payments"], valid_orders
    )
    rules.extend(pay_rules)

    cleaned["order_reviews"], rev_rules = _clean_order_reviews(
        interim_tables["order_reviews"], valid_orders
    )
    rules.extend(rev_rules)

    cleaned["geolocation"], geo_rules = _clean_geolocation(interim_tables["geolocation"])
    rules.extend(geo_rules)

    # Preserve canonical RAW_DATASETS key ordering
    ordered_cleaned = {key: cleaned[key] for key in RAW_DATASETS}
    for record in rules:
        log_event(
            LOGGER,
            logging.INFO,
            "cleaning_rule_applied",
            rule_id=record.rule_id,
            table=record.table,
            action=record.action,
            rows_affected=record.rows_affected,
        )
    return ordered_cleaned, rules


def cleaning_log_to_dataframe(records: list[CleaningRuleRecord]) -> pd.DataFrame:
    """Convert cleaning rule records into a canonical DataFrame for `cleaning_log.csv`."""
    columns = ["rule_id", "table", "description", "rows_affected", "action", "rationale"]
    if not records:
        return pd.DataFrame(columns=columns)
    df = pd.DataFrame([asdict(rec) for rec in records], columns=columns)
    df["rule_id"] = df["rule_id"].astype("string")
    df["table"] = df["table"].astype("string")
    df["description"] = df["description"].astype("string")
    df["rows_affected"] = df["rows_affected"].astype("Int64")
    df["action"] = df["action"].astype("string")
    df["rationale"] = df["rationale"].astype("string")
    return df


def save_processed_tables(
    processed_tables: dict[str, pd.DataFrame],
    cleaning_log: pd.DataFrame,
    processed_dir: Path,
) -> list[Path]:
    """Write cleaned tables and `cleaning_log.csv` deterministically as UTF-8 CSVs."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for key, df in processed_tables.items():
        out_path = processed_dir / f"{key}.csv"
        df.to_csv(out_path, index=False, lineterminator="\n")
        written.append(out_path)
        log_event(
            LOGGER, logging.INFO, "processed_saved", table=key, rows=len(df), path=str(out_path)
        )

    log_path = processed_dir / "cleaning_log.csv"
    cleaning_log.to_csv(log_path, index=False, lineterminator="\n")
    written.append(log_path)
    log_event(
        LOGGER,
        logging.INFO,
        "cleaning_log_saved",
        rules=len(cleaning_log),
        path=str(log_path),
    )
    return written


def load_processed_tables(processed_dir: Path) -> dict[str, pd.DataFrame]:
    """Load processed CSVs back with explicit dtypes matching processed schemas."""
    bool_cols_by_table: dict[str, tuple[str, ...]] = {
        "orders": (
            "is_revenue_order",
            "is_delivered",
            "is_valid_delivery_duration",
            "has_date_anomaly",
            "is_analysis_window",
            "is_dense_month",
        ),
        "customers": (),
        "order_items": (
            "has_nonpositive_price",
            "has_negative_freight",
            "is_orphan_order",
            "is_orphan_product",
            "is_orphan_seller",
        ),
        "order_payments": (
            "has_zero_installments",
            "has_negative_value",
            "is_not_defined_payment",
            "is_orphan_order",
        ),
        "order_reviews": (
            "is_duplicate_review_id",
            "is_multi_review_order",
            "has_comment",
            "is_orphan_order",
            "is_latest_order_review",
        ),
        "products": (
            "is_category_missing",
            "is_category_untranslated",
            "has_missing_dimensions",
            "has_nonpositive_dimensions",
        ),
        "sellers": (),
        "geolocation": ("is_out_of_brazil_bounds",),
        "category_translation": (),
    }
    extra_string_cols: dict[str, tuple[str, ...]] = {
        "customers": ("customer_city_normalized",),
        "sellers": ("seller_city_normalized",),
        "products": ("product_category_name_english",),
        "geolocation": ("geolocation_city_normalized",),
    }

    tables: dict[str, pd.DataFrame] = {}
    for key, spec in RAW_DATASETS.items():
        path = processed_dir / f"{key}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"Missing processed file: {path}")
        df = load_raw_as_text(path)
        for col in spec.string_cols + extra_string_cols.get(key, ()):
            if col in df.columns:
                df[col] = df[col].astype("string")
        int_cols = spec.int_cols
        if key == "products":
            int_cols = ("product_name_length", "product_description_length", "product_photos_qty")
        for col in int_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
        for col in spec.float_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
        for col in spec.datetime_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")
        for col in bool_cols_by_table[key]:
            df[col] = (
                df[col].map({"True": True, "False": False, True: True, False: False}).astype(bool)
            )
        tables[key] = df
    return tables
