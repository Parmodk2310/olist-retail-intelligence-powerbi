"""Pandera schema definitions and validation gate for Milestone M3."""

from __future__ import annotations

import logging

import pandas as pd
import pandera.pandas as pa

from src.logging_setup import log_event
from src.validation.constants import (
    ACCEPTED_ORDER_STATUSES,
    ACCEPTED_PAYMENT_TYPES,
    BRAZIL_STATE_CODES,
)

LOGGER = logging.getLogger("retail_analytics.validation")


class SchemaValidationError(ValueError):
    """Raised when one or more processed tables fail Pandera schema validation."""


def _unique_composite(cols: list[str]) -> pa.Check:
    """Create a DataFrame-level uniqueness check for a composite primary key."""
    return pa.Check(
        lambda df: not df.duplicated(subset=cols).any(),
        name=f"unique_composite({','.join(cols)})",
        error=f"Duplicate composite key detected on ({', '.join(cols)})",
    )


def _no_exact_duplicates() -> pa.Check:
    """Create a DataFrame-level check ensuring zero exact duplicate rows."""
    return pa.Check(
        lambda df: not df.duplicated().any(),
        name="no_exact_duplicates",
        error="Exact duplicate rows detected",
    )


def _one_latest_review_per_order() -> pa.Check:
    """Ensure every order in order_reviews has exactly one row marked is_latest_order_review."""

    def _check(df: pd.DataFrame) -> bool:
        if df.empty:
            return True
        counts = df.groupby("order_id")["is_latest_order_review"].sum()
        return bool((counts == 1).all())

    return pa.Check(
        _check,
        name="one_latest_review_per_order",
        error="Each order_id in order_reviews must have exactly one is_latest_order_review=True",
    )


ZIP_PREFIX_CHECK = pa.Check.str_matches(r"^\d{5}$")


PROCESSED_SCHEMAS: dict[str, pa.DataFrameSchema] = {
    "orders": pa.DataFrameSchema(
        columns={
            "order_id": pa.Column(pa.String, unique=True, nullable=False),
            "customer_id": pa.Column(pa.String, nullable=False),
            "order_status": pa.Column(
                pa.String, pa.Check.isin(sorted(ACCEPTED_ORDER_STATUSES)), nullable=False
            ),
            "order_purchase_timestamp": pa.Column(pa.DateTime, nullable=False),
            "order_approved_at": pa.Column(pa.DateTime, nullable=True),
            "order_delivered_carrier_date": pa.Column(pa.DateTime, nullable=True),
            "order_delivered_customer_date": pa.Column(pa.DateTime, nullable=True),
            "order_estimated_delivery_date": pa.Column(pa.DateTime, nullable=False),
            "is_revenue_order": pa.Column(pa.Bool, nullable=False),
            "is_delivered": pa.Column(pa.Bool, nullable=False),
            "is_valid_delivery_duration": pa.Column(pa.Bool, nullable=False),
            "has_date_anomaly": pa.Column(pa.Bool, nullable=False),
            "is_analysis_window": pa.Column(pa.Bool, nullable=False),
            "is_dense_month": pa.Column(pa.Bool, nullable=False),
        },
        strict=True,
    ),
    "customers": pa.DataFrameSchema(
        columns={
            "customer_id": pa.Column(pa.String, unique=True, nullable=False),
            "customer_unique_id": pa.Column(pa.String, nullable=False),
            "customer_zip_code_prefix": pa.Column(pa.String, ZIP_PREFIX_CHECK, nullable=False),
            "customer_city": pa.Column(pa.String, nullable=False),
            "customer_state": pa.Column(
                pa.String, pa.Check.isin(sorted(BRAZIL_STATE_CODES)), nullable=False
            ),
            "customer_city_normalized": pa.Column(pa.String, nullable=False),
        },
        strict=True,
    ),
    "order_items": pa.DataFrameSchema(
        columns={
            "order_id": pa.Column(pa.String, nullable=False),
            "order_item_id": pa.Column(pa.Int64, pa.Check.ge(1), nullable=False),
            "product_id": pa.Column(pa.String, nullable=False),
            "seller_id": pa.Column(pa.String, nullable=False),
            "shipping_limit_date": pa.Column(pa.DateTime, nullable=False),
            "price": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=False),
            "freight_value": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=False),
            "has_nonpositive_price": pa.Column(pa.Bool, nullable=False),
            "has_negative_freight": pa.Column(pa.Bool, nullable=False),
            "is_orphan_order": pa.Column(pa.Bool, nullable=False),
            "is_orphan_product": pa.Column(pa.Bool, nullable=False),
            "is_orphan_seller": pa.Column(pa.Bool, nullable=False),
        },
        checks=[_unique_composite(["order_id", "order_item_id"])],
        strict=True,
    ),
    "order_payments": pa.DataFrameSchema(
        columns={
            "order_id": pa.Column(pa.String, nullable=False),
            "payment_sequential": pa.Column(pa.Int64, pa.Check.ge(1), nullable=False),
            "payment_type": pa.Column(
                pa.String, pa.Check.isin(sorted(ACCEPTED_PAYMENT_TYPES)), nullable=False
            ),
            "payment_installments": pa.Column(pa.Int64, pa.Check.ge(0), nullable=False),
            "payment_value": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=False),
            "has_zero_installments": pa.Column(pa.Bool, nullable=False),
            "has_negative_value": pa.Column(pa.Bool, nullable=False),
            "is_not_defined_payment": pa.Column(pa.Bool, nullable=False),
            "is_orphan_order": pa.Column(pa.Bool, nullable=False),
        },
        checks=[_unique_composite(["order_id", "payment_sequential"])],
        strict=True,
    ),
    "order_reviews": pa.DataFrameSchema(
        columns={
            "review_id": pa.Column(pa.String, nullable=False),
            "order_id": pa.Column(pa.String, nullable=False),
            "review_score": pa.Column(pa.Int64, pa.Check.isin([1, 2, 3, 4, 5]), nullable=False),
            "review_comment_title": pa.Column(pa.String, nullable=True),
            "review_comment_message": pa.Column(pa.String, nullable=True),
            "review_creation_date": pa.Column(pa.DateTime, nullable=False),
            "review_answer_timestamp": pa.Column(pa.DateTime, nullable=False),
            "is_duplicate_review_id": pa.Column(pa.Bool, nullable=False),
            "is_multi_review_order": pa.Column(pa.Bool, nullable=False),
            "has_comment": pa.Column(pa.Bool, nullable=False),
            "is_orphan_order": pa.Column(pa.Bool, nullable=False),
            "is_latest_order_review": pa.Column(pa.Bool, nullable=False),
        },
        checks=[
            _unique_composite(["review_id", "order_id"]),
            _one_latest_review_per_order(),
        ],
        strict=True,
    ),
    "products": pa.DataFrameSchema(
        columns={
            "product_id": pa.Column(pa.String, unique=True, nullable=False),
            "product_category_name": pa.Column(pa.String, nullable=True),
            "product_name_length": pa.Column(pa.Int64, pa.Check.ge(0), nullable=True),
            "product_description_length": pa.Column(pa.Int64, pa.Check.ge(0), nullable=True),
            "product_photos_qty": pa.Column(pa.Int64, pa.Check.ge(0), nullable=True),
            "product_weight_g": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=True),
            "product_length_cm": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=True),
            "product_height_cm": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=True),
            "product_width_cm": pa.Column(pa.Float64, pa.Check.ge(0.0), nullable=True),
            "is_category_missing": pa.Column(pa.Bool, nullable=False),
            "is_category_untranslated": pa.Column(pa.Bool, nullable=False),
            "product_category_name_english": pa.Column(pa.String, nullable=False),
            "has_missing_dimensions": pa.Column(pa.Bool, nullable=False),
            "has_nonpositive_dimensions": pa.Column(pa.Bool, nullable=False),
        },
        strict=True,
    ),
    "sellers": pa.DataFrameSchema(
        columns={
            "seller_id": pa.Column(pa.String, unique=True, nullable=False),
            "seller_zip_code_prefix": pa.Column(pa.String, ZIP_PREFIX_CHECK, nullable=False),
            "seller_city": pa.Column(pa.String, nullable=False),
            "seller_state": pa.Column(
                pa.String, pa.Check.isin(sorted(BRAZIL_STATE_CODES)), nullable=False
            ),
            "seller_city_normalized": pa.Column(pa.String, nullable=False),
        },
        strict=True,
    ),
    "geolocation": pa.DataFrameSchema(
        columns={
            "geolocation_zip_code_prefix": pa.Column(pa.String, ZIP_PREFIX_CHECK, nullable=False),
            "geolocation_lat": pa.Column(pa.Float64, nullable=False),
            "geolocation_lng": pa.Column(pa.Float64, nullable=False),
            "geolocation_city": pa.Column(pa.String, nullable=False),
            "geolocation_state": pa.Column(
                pa.String, pa.Check.isin(sorted(BRAZIL_STATE_CODES)), nullable=False
            ),
            "geolocation_city_normalized": pa.Column(pa.String, nullable=False),
            "is_out_of_brazil_bounds": pa.Column(pa.Bool, nullable=False),
        },
        checks=[_no_exact_duplicates()],
        strict=True,
    ),
    "category_translation": pa.DataFrameSchema(
        columns={
            "product_category_name": pa.Column(pa.String, unique=True, nullable=False),
            "product_category_name_english": pa.Column(pa.String, nullable=False),
        },
        strict=True,
    ),
}

CLEANING_LOG_SCHEMA = pa.DataFrameSchema(
    columns={
        "rule_id": pa.Column(pa.String, unique=True, nullable=False),
        "table": pa.Column(pa.String, nullable=False),
        "description": pa.Column(pa.String, nullable=False),
        "rows_affected": pa.Column(pa.Int64, pa.Check.ge(0), nullable=False),
        "action": pa.Column(pa.String, pa.Check.isin(["flag", "fix", "drop"]), nullable=False),
        "rationale": pa.Column(pa.String, nullable=False),
    },
    strict=True,
)


def _summarize_schema_errors(
    table: str, exc: pa.errors.SchemaErrors | pa.errors.SchemaError
) -> str:
    """Format a concise summary of Pandera failures for one table."""
    if isinstance(exc, pa.errors.SchemaErrors):
        failure_df = exc.failure_cases
        n_failures = len(failure_df)
        sample_cols = [c for c in ("column", "check", "failure_case") if c in failure_df.columns]
        sample = failure_df[sample_cols].head(5).to_dict(orient="records")
        return f"{table}: {n_failures} failure(s); sample={sample}"
    return f"{table}: {exc}"


def validate_processed_tables(
    processed_tables: dict[str, pd.DataFrame],
    cleaning_log: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Validate all processed tables (and optional cleaning log) with Pandera."""
    validated: dict[str, pd.DataFrame] = {}
    errors: list[str] = []

    for name, schema in PROCESSED_SCHEMAS.items():
        if name not in processed_tables:
            errors.append(f"{name}: missing table from processed_tables")
            continue
        try:
            validated[name] = schema.validate(processed_tables[name], lazy=True)
            log_event(
                LOGGER,
                logging.INFO,
                "schema_validated",
                table=name,
                rows=len(validated[name]),
            )
        except (pa.errors.SchemaErrors, pa.errors.SchemaError) as exc:
            errors.append(_summarize_schema_errors(name, exc))

    if cleaning_log is not None:
        try:
            CLEANING_LOG_SCHEMA.validate(cleaning_log, lazy=True)
            log_event(
                LOGGER,
                logging.INFO,
                "schema_validated",
                table="cleaning_log",
                rows=len(cleaning_log),
            )
        except (pa.errors.SchemaErrors, pa.errors.SchemaError) as exc:
            errors.append(_summarize_schema_errors("cleaning_log", exc))

    if errors:
        summary = f"Pandera validation failed for {len(errors)} table(s): " + " | ".join(errors)
        log_event(LOGGER, logging.ERROR, "schema_validation_failed", summary=summary)
        raise SchemaValidationError(summary)

    return validated
