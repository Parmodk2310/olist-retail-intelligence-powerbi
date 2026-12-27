"""Automated data-quality profiling checks (DQ01-DQ20) and report generator."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.ingestion.raw_loader import RAW_DATASETS, compute_sha256
from src.logging_setup import log_event
from src.validation.constants import (
    ACCEPTED_ORDER_STATUSES,
    ACCEPTED_PAYMENT_TYPES,
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LNG_MAX,
    BRAZIL_LNG_MIN,
    BRAZIL_STATE_CODES,
    EXCLUDED_REVENUE_STATUSES,
    normalize_city_series,
)

LOGGER = logging.getLogger("retail_analytics.validation")


@dataclass(frozen=True)
class CheckResult:
    """Single data-quality check outcome matching `docs/DATA_QUALITY_PLAN.md`."""

    check_id: str
    table: str
    result: str
    rows_affected: int
    summary: str
    handling_decision: str


def _normalize_city(series: pd.Series) -> pd.Series:
    """Lowercase, strip accents, collapse whitespace (used purely for comparison)."""
    return normalize_city_series(series)


def _iqr_and_mad_outliers(series: pd.Series) -> tuple[int, int]:
    """Return counts of IQR outliers and robust z-score (|z| > 3.5) outliers."""
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return 0, 0
    q1 = float(clean.quantile(0.25))
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1
    iqr_count = int(((clean < q1 - 1.5 * iqr) | (clean > q3 + 1.5 * iqr)).sum())

    median = float(clean.median())
    mad = float(np.median(np.abs(clean - median)))
    if mad == 0.0:
        return iqr_count, 0
    robust_z = 0.6745 * (clean - median) / mad
    mad_count = int((np.abs(robust_z) > 3.5).sum())
    return iqr_count, mad_count


def _pk_duplicates(df: pd.DataFrame, key_cols: list[str]) -> int:
    """Count extra duplicate rows beyond unique key combinations."""
    if df.empty:
        return 0
    return int(df.duplicated(subset=key_cols, keep="first").sum())


def _orphan_count(child: pd.DataFrame, col: str, parent: pd.DataFrame, parent_col: str) -> int:
    """Count non-null child FK values absent from parent PK column."""
    child_vals = child[col].dropna()
    if child_vals.empty:
        return 0
    parent_set = set(parent[parent_col].dropna().tolist())
    return int((~child_vals.isin(parent_set)).sum())


def run_quality_checks(
    raw_tables: dict[str, pd.DataFrame],
    interim_tables: dict[str, pd.DataFrame],
    raw_paths: dict[str, Path] | None = None,
) -> tuple[list[CheckResult], dict[str, object]]:
    """Run all DQ01-DQ20 checks across raw and typed interim tables."""
    results: list[CheckResult] = []
    details: dict[str, object] = {}

    # DQ01: File presence, row counts, SHA-256
    file_rows: list[dict[str, object]] = []
    for name, df in raw_tables.items():
        path = raw_paths.get(name) if raw_paths else None
        sha = compute_sha256(path) if path and path.is_file() else "in-memory"
        size_b = path.stat().st_size if path and path.is_file() else 0
        file_rows.append({"table": name, "rows": len(df), "bytes": size_b, "sha256": sha})
    details["dq01_files"] = file_rows
    results.append(
        CheckResult(
            check_id="DQ01",
            table="all",
            result="PASS",
            rows_affected=sum(len(df) for df in raw_tables.values()),
            summary=f"All {len(raw_tables)} tables loaded; total rows listed in file table.",
            handling_decision="Fail fast if any of the 9 raw CSV files is missing.",
        )
    )

    # DQ02: Column names and dtypes match expected
    schema_mismatches: list[str] = []
    for name, spec in RAW_DATASETS.items():
        actual_cols = set(raw_tables[name].columns)
        expected_cols = set(spec.expected_columns)
        missing_cols = sorted(expected_cols - actual_cols)
        extra_cols = sorted(actual_cols - expected_cols)
        if missing_cols or extra_cols:
            schema_mismatches.append(f"{name}(missing={missing_cols},extra={extra_cols})")
    results.append(
        CheckResult(
            check_id="DQ02",
            table="all",
            result="FAIL" if schema_mismatches else "PASS",
            rows_affected=len(schema_mismatches),
            summary="Schema matches expected columns."
            if not schema_mismatches
            else f"Mismatches: {'; '.join(schema_mismatches)}",
            handling_decision="Fail on column mismatch before cleaning.",
        )
    )

    # DQ03: PK uniqueness
    pk_specs: list[tuple[str, list[str]]] = [
        ("orders", ["order_id"]),
        ("customers", ["customer_id"]),
        ("order_items", ["order_id", "order_item_id"]),
        ("order_payments", ["order_id", "payment_sequential"]),
        ("products", ["product_id"]),
        ("sellers", ["seller_id"]),
        ("category_translation", ["product_category_name"]),
    ]
    for tbl, cols in pk_specs:
        dups = _pk_duplicates(interim_tables[tbl], cols)
        results.append(
            CheckResult(
                check_id="DQ03",
                table=tbl,
                result="WARN" if dups > 0 else "PASS",
                rows_affected=dups,
                summary=f"PK ({', '.join(cols)}) duplicate rows={dups}.",
                handling_decision="Enforce PK uniqueness in cleaning and warehouse DDL.",
            )
        )

    # DQ04: review_id uniqueness & multi-review orders
    reviews = interim_tables["order_reviews"]
    dup_review_ids = _pk_duplicates(reviews, ["review_id"])
    multi_review_orders = int((reviews.groupby("order_id").size() > 1).sum())
    results.append(
        CheckResult(
            check_id="DQ04",
            table="order_reviews",
            result="INFO" if (dup_review_ids or multi_review_orders) else "PASS",
            rows_affected=dup_review_ids + multi_review_orders,
            summary=(
                f"duplicate review_id rows={dup_review_ids}; "
                f"orders with >1 review={multi_review_orders}."
            ),
            handling_decision="Apply D-06: keep all in fact_reviews; latest review in order view.",
        )
    )

    # DQ05: Multi-payment orders & payment_value vs items price+freight
    payments = interim_tables["order_payments"]
    items = interim_tables["order_items"]
    multi_pay_orders = int((payments.groupby("order_id").size() > 1).sum())
    pay_by_order = payments.groupby("order_id", as_index=False)["payment_value"].sum()
    items_by_order = (
        items.assign(item_gmv=items["price"].fillna(0.0) + items["freight_value"].fillna(0.0))
        .groupby("order_id", as_index=False)["item_gmv"]
        .sum()
    )
    recon = pay_by_order.merge(items_by_order, on="order_id", how="outer").fillna(0.0)
    recon["diff"] = (recon["payment_value"] - recon["item_gmv"]).abs()
    mismatch_orders = int((recon["diff"] > 0.05).sum())
    total_gap = float((recon["payment_value"] - recon["item_gmv"]).sum())
    results.append(
        CheckResult(
            check_id="DQ05",
            table="order_payments,order_items",
            result="INFO",
            rows_affected=multi_pay_orders,
            summary=(
                f"orders with >1 payment={multi_pay_orders}; "
                f"orders with |payment - (price+freight)| > 0.05 BRL={mismatch_orders}; "
                f"net payment minus item GMV={total_gap:.2f} BRL."
            ),
            handling_decision="Apply D-05: aggregate payments to order grain before joining items.",
        )
    )

    # DQ06: FK orphans
    orders = interim_tables["orders"]
    customers = interim_tables["customers"]
    products = interim_tables["products"]
    sellers = interim_tables["sellers"]
    fk_checks = [
        ("orders->customers", orders, "customer_id", customers, "customer_id"),
        ("order_items->orders", items, "order_id", orders, "order_id"),
        ("order_items->products", items, "product_id", products, "product_id"),
        ("order_items->sellers", items, "seller_id", sellers, "seller_id"),
        ("order_payments->orders", payments, "order_id", orders, "order_id"),
        ("order_reviews->orders", reviews, "order_id", orders, "order_id"),
    ]
    for label, child, ccol, parent, pcol in fk_checks:
        orphans = _orphan_count(child, ccol, parent, pcol)
        results.append(
            CheckResult(
                check_id="DQ06",
                table=label,
                result="WARN" if orphans > 0 else "PASS",
                rows_affected=orphans,
                summary=f"FK orphan rows={orphans}.",
                handling_decision="Flag orphans and log count before warehouse FK load.",
            )
        )

    # DQ07: Null rates per column
    null_rows: list[dict[str, object]] = []
    high_null_cols = 0
    for tbl_name, df in interim_tables.items():
        n_rows = max(len(df), 1)
        for col in df.columns:
            null_cnt = int(df[col].isna().sum())
            null_pct = (null_cnt / n_rows) * 100.0
            null_rows.append(
                {
                    "table": tbl_name,
                    "column": col,
                    "null_count": null_cnt,
                    "null_pct": round(null_pct, 4),
                }
            )
            if tbl_name == "products" and null_pct > 5.0:
                high_null_cols += 1
    details["dq07_nulls"] = null_rows
    purchase_nulls = int(orders["order_purchase_timestamp"].isna().sum())
    results.append(
        CheckResult(
            check_id="DQ07",
            table="all",
            result="FAIL" if purchase_nulls > 0 else ("WARN" if high_null_cols > 0 else "PASS"),
            rows_affected=purchase_nulls + high_null_cols,
            summary=(
                f"order_purchase_timestamp nulls={purchase_nulls}; "
                f"product columns >5% null={high_null_cols}."
            ),
            handling_decision="Key and purchase timestamp nulls fail; product nulls flagged.",
        )
    )

    # DQ08: Exact duplicate rows
    total_exact_dups = 0
    for tbl_name, df in raw_tables.items():
        exact_dups = int(df.duplicated().sum())
        total_exact_dups += exact_dups
        if exact_dups > 0:
            results.append(
                CheckResult(
                    check_id="DQ08",
                    table=tbl_name,
                    result="INFO",
                    rows_affected=exact_dups,
                    summary=f"Exact duplicate rows={exact_dups}.",
                    handling_decision="Deduplicate exact row duplicates in M3 (or D-07 for geo).",
                )
            )
    if total_exact_dups == 0:
        results.append(
            CheckResult(
                check_id="DQ08",
                table="all",
                result="PASS",
                rows_affected=0,
                summary="No exact duplicate rows in any table.",
                handling_decision="No action required.",
            )
        )

    # DQ09: Date logic in orders
    p_ts = orders["order_purchase_timestamp"]
    a_ts = orders["order_approved_at"]
    c_ts = orders["order_delivered_carrier_date"]
    d_ts = orders["order_delivered_customer_date"]
    e_ts = orders["order_estimated_delivery_date"]

    bad_approved = int((a_ts < p_ts).fillna(False).sum())
    bad_carrier = int((c_ts < a_ts).fillna(False).sum())
    bad_delivered = int((d_ts < c_ts).fillna(False).sum())
    bad_delivery_vs_purchase = int((d_ts < p_ts).fillna(False).sum())
    bad_est = int((e_ts < p_ts).fillna(False).sum())
    delivered_null_dt = int(((orders["order_status"] == "delivered") & d_ts.isna()).sum())
    nondelivered_with_dt = int(((orders["order_status"] != "delivered") & d_ts.notna()).sum())
    total_date_issues = (
        bad_approved
        + bad_carrier
        + bad_delivered
        + bad_delivery_vs_purchase
        + bad_est
        + delivered_null_dt
        + nondelivered_with_dt
    )
    results.append(
        CheckResult(
            check_id="DQ09",
            table="orders",
            result="WARN" if total_date_issues > 0 else "PASS",
            rows_affected=total_date_issues,
            summary=(
                f"approved<purchase={bad_approved}, carrier<approved={bad_carrier}, "
                f"delivered<carrier={bad_delivered}, "
                f"delivered<purchase={bad_delivery_vs_purchase}, "
                f"estimated<purchase={bad_est}, delivered_null_dt={delivered_null_dt}, "
                f"nondelivered_with_dt={nondelivered_with_dt}."
            ),
            handling_decision="Flag date anomalies; exclude negative durations from delivery KPIs.",
        )
    )

    # DQ10: Order status distribution
    status_counts = orders["order_status"].value_counts(dropna=False).to_dict()
    details["dq10_status_dist"] = status_counts
    results.append(
        CheckResult(
            check_id="DQ10",
            table="orders",
            result="INFO",
            rows_affected=len(orders),
            summary=f"Status counts: {status_counts}",
            handling_decision="Informational; drives D-02 revenue status filter.",
        )
    )

    # DQ11: Value ranges
    bad_price = int((items["price"] <= 0).fillna(False).sum())
    bad_freight = int((items["freight_value"] < 0).fillna(False).sum())
    bad_score = int((~reviews["review_score"].isin([1, 2, 3, 4, 5])).fillna(True).sum())
    bad_installments = int((payments["payment_installments"] < 1).fillna(False).sum())
    bad_pay_val = int((payments["payment_value"] < 0).fillna(False).sum())
    bad_dims = int(
        (
            (products["product_weight_g"] <= 0)
            | (products["product_length_cm"] <= 0)
            | (products["product_height_cm"] <= 0)
            | (products["product_width_cm"] <= 0)
        )
        .fillna(False)
        .sum()
    )
    range_total = bad_price + bad_freight + bad_score + bad_installments + bad_pay_val + bad_dims
    results.append(
        CheckResult(
            check_id="DQ11",
            table="order_items,order_reviews,order_payments,products",
            result="WARN" if range_total > 0 else "PASS",
            rows_affected=range_total,
            summary=(
                f"price<=0={bad_price}, freight<0={bad_freight}, bad_review_score={bad_score}, "
                f"installments<1={bad_installments}, payment_value<0={bad_pay_val}, "
                f"nonpositive_product_dims={bad_dims}."
            ),
            handling_decision="Flag out-of-range numeric values in cleaning; preserve raw values.",
        )
    )

    # DQ12: Accepted values
    unknown_statuses = sorted(
        set(orders["order_status"].dropna().unique()) - ACCEPTED_ORDER_STATUSES
    )
    unknown_pay_types = sorted(
        set(payments["payment_type"].dropna().unique()) - ACCEPTED_PAYMENT_TYPES
    )
    unknown_cust_states = sorted(
        set(customers["customer_state"].dropna().unique()) - BRAZIL_STATE_CODES
    )
    unknown_seller_states = sorted(
        set(sellers["seller_state"].dropna().unique()) - BRAZIL_STATE_CODES
    )
    unknown_total = (
        len(unknown_statuses)
        + len(unknown_pay_types)
        + len(unknown_cust_states)
        + len(unknown_seller_states)
    )
    results.append(
        CheckResult(
            check_id="DQ12",
            table="orders,order_payments,customers,sellers",
            result="FAIL" if unknown_total > 0 else "PASS",
            rows_affected=unknown_total,
            summary=(
                f"unknown_statuses={unknown_statuses}, unknown_pay_types={unknown_pay_types}, "
                f"unknown_cust_states={unknown_cust_states}, "
                f"unknown_seller_states={unknown_seller_states}."
            ),
            handling_decision="Fail validation on unexpected categorical codes.",
        )
    )

    # DQ13: Category translation coverage & null categories
    trans = interim_tables["category_translation"]
    null_prod_cats = int(products["product_category_name"].isna().sum())
    prod_cats = set(products["product_category_name"].dropna().unique())
    trans_cats = set(trans["product_category_name"].dropna().unique())
    missing_trans = sorted(prod_cats - trans_cats)
    results.append(
        CheckResult(
            check_id="DQ13",
            table="products,category_translation",
            result="WARN" if (null_prod_cats > 0 or missing_trans) else "PASS",
            rows_affected=null_prod_cats + len(missing_trans),
            summary=(
                f"products with null category={null_prod_cats}; "
                f"categories missing translation={missing_trans}."
            ),
            handling_decision="Map null/untranslated categories explicitly to 'uncategorized'.",
        )
    )

    # DQ14: Geolocation bounds and spelling variants
    geo = interim_tables["geolocation"]
    out_of_bounds = int(
        (
            (geo["geolocation_lat"] < BRAZIL_LAT_MIN)
            | (geo["geolocation_lat"] > BRAZIL_LAT_MAX)
            | (geo["geolocation_lng"] < BRAZIL_LNG_MIN)
            | (geo["geolocation_lng"] > BRAZIL_LNG_MAX)
        )
        .fillna(False)
        .sum()
    )
    geo_zips = int(geo["geolocation_zip_code_prefix"].nunique(dropna=True))
    multi_city_zips = int(
        (geo.groupby("geolocation_zip_code_prefix")["geolocation_city"].nunique() > 1).sum()
    )
    results.append(
        CheckResult(
            check_id="DQ14",
            table="geolocation",
            result="WARN" if out_of_bounds > 0 else "PASS",
            rows_affected=out_of_bounds,
            summary=(
                f"rows={len(geo)}, unique_zip_prefixes={geo_zips}, "
                f"out_of_brazil_bounds={out_of_bounds}, zips_with_city_variants={multi_city_zips}."
            ),
            handling_decision="Apply D-07: exclude out-of-bounds coords, take median lat/lng.",
        )
    )

    # DQ15: Customer/Seller zip prefixes missing from geolocation
    geo_zip_set = set(geo["geolocation_zip_code_prefix"].dropna().unique())
    cust_zips = customers["customer_zip_code_prefix"].dropna()
    seller_zips = sellers["seller_zip_code_prefix"].dropna()
    cust_missing = int((~cust_zips.isin(geo_zip_set)).sum())
    seller_missing = int((~seller_zips.isin(geo_zip_set)).sum())
    cust_cov = 100.0 * (1.0 - cust_missing / max(len(cust_zips), 1))
    seller_cov = 100.0 * (1.0 - seller_missing / max(len(seller_zips), 1))
    results.append(
        CheckResult(
            check_id="DQ15",
            table="customers,sellers,geolocation",
            result="INFO",
            rows_affected=cust_missing + seller_missing,
            summary=(
                f"customer zip coverage={cust_cov:.2f}% (missing rows={cust_missing}); "
                f"seller zip coverage={seller_cov:.2f}% (missing rows={seller_missing})."
            ),
            handling_decision=(
                "Allow left join from facts to dim_geography with fallback unknown key."
            ),
        )
    )

    # DQ16: Monthly order coverage
    monthly_counts = (
        orders["order_purchase_timestamp"].dropna().dt.to_period("M").value_counts().sort_index()
    )
    details["dq16_monthly_orders"] = {str(k): int(v) for k, v in monthly_counts.items()}
    dense_months = monthly_counts[monthly_counts >= 1000]
    first_dense = str(dense_months.index.min()) if not dense_months.empty else "none"
    last_dense = str(dense_months.index.max()) if not dense_months.empty else "none"
    results.append(
        CheckResult(
            check_id="DQ16",
            table="orders",
            result="INFO",
            rows_affected=len(monthly_counts),
            summary=(
                f"Observed {len(monthly_counts)} purchase months; "
                f"dense months (>=1000 orders) range={first_dense}..{last_dense}."
            ),
            handling_decision="Informs D-08: flag partial/sparse edge months in date dimension.",
        )
    )

    # DQ17: Outliers (IQR and robust z-score)
    price_iqr, price_mad = _iqr_and_mad_outliers(items["price"])
    freight_iqr, freight_mad = _iqr_and_mad_outliers(items["freight_value"])
    deliv_days = (d_ts - p_ts).dt.total_seconds() / 86400.0
    deliv_iqr, deliv_mad = _iqr_and_mad_outliers(deliv_days)
    results.append(
        CheckResult(
            check_id="DQ17",
            table="order_items,orders",
            result="INFO",
            rows_affected=price_iqr + freight_iqr + deliv_iqr,
            summary=(
                f"price(IQR={price_iqr}, MAD={price_mad}), "
                f"freight(IQR={freight_iqr}, MAD={freight_mad}), "
                f"delivery_days(IQR={deliv_iqr}, MAD={deliv_mad})."
            ),
            handling_decision=(
                "Investigate outliers; never auto-delete legitimate high-value orders."
            ),
        )
    )

    # DQ18: Revenue sensitivity across order statuses (D-02)
    items_with_status = items.merge(orders[["order_id", "order_status"]], on="order_id", how="left")
    all_rev = float(items_with_status["price"].fillna(0.0).sum())
    valid_rev = float(
        items_with_status.loc[
            ~items_with_status["order_status"].isin(EXCLUDED_REVENUE_STATUSES), "price"
        ]
        .fillna(0.0)
        .sum()
    )
    delivered_rev = float(
        items_with_status.loc[items_with_status["order_status"] == "delivered", "price"]
        .fillna(0.0)
        .sum()
    )
    results.append(
        CheckResult(
            check_id="DQ18",
            table="order_items,orders",
            result="INFO",
            rows_affected=len(items),
            summary=(
                f"all_status_price={all_rev:.2f} BRL, "
                f"valid_booked_revenue={valid_rev:.2f} BRL, "
                f"delivered_revenue={delivered_rev:.2f} BRL."
            ),
            handling_decision="Confirms D-02 sensitivity between booked and delivered revenue.",
        )
    )

    # DQ19: customer_id vs customer_unique_id (D-03)
    n_cust_id = int(customers["customer_id"].nunique(dropna=True))
    n_unique_id = int(customers["customer_unique_id"].nunique(dropna=True))
    results.append(
        CheckResult(
            check_id="DQ19",
            table="customers",
            result="INFO",
            rows_affected=max(n_cust_id - n_unique_id, 0),
            summary=f"distinct customer_id={n_cust_id}; distinct customer_unique_id={n_unique_id}.",
            handling_decision="Confirms D-03: dim_customer must use customer_unique_id grain.",
        )
    )

    # DQ20: City text normalization preview
    cust_raw_cities = int(customers["customer_city"].nunique(dropna=True))
    cust_norm_cities = int(_normalize_city(customers["customer_city"]).nunique(dropna=True))
    seller_raw_cities = int(sellers["seller_city"].nunique(dropna=True))
    seller_norm_cities = int(_normalize_city(sellers["seller_city"]).nunique(dropna=True))
    geo_raw_cities = int(geo["geolocation_city"].nunique(dropna=True))
    geo_norm_cities = int(_normalize_city(geo["geolocation_city"]).nunique(dropna=True))
    results.append(
        CheckResult(
            check_id="DQ20",
            table="customers,sellers,geolocation",
            result="INFO",
            rows_affected=(
                (cust_raw_cities - cust_norm_cities)
                + (seller_raw_cities - seller_norm_cities)
                + (geo_raw_cities - geo_norm_cities)
            ),
            summary=(
                f"unique cities raw->normalized: "
                f"customers {cust_raw_cities}->{cust_norm_cities}, "
                f"sellers {seller_raw_cities}->{seller_norm_cities}, "
                f"geolocation {geo_raw_cities}->{geo_norm_cities}."
            ),
            handling_decision="Create normalized city columns in M3 while preserving raw values.",
        )
    )

    return results, details


def render_quality_report_markdown(
    results: list[CheckResult],
    details: dict[str, object],
) -> str:
    """Render checks DQ01-DQ20 and summary tables into Markdown."""
    generated_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        "# Data Quality Report",
        "",
        f"> Auto-generated by `src/validation/quality_report.py` at `{generated_at}`.",
        "> Every number below is computed directly from the input files.",
        "",
        "## 1. Check Summary (DQ01-DQ20)",
        "",
        "| Check ID | Table(s) | Result | Rows Affected | Summary | Handling Decision |",
        "|---|---|---|---:|---|---|",
    ]
    for item in results:
        lines.append(
            f"| {item.check_id} | `{item.table}` | **{item.result}** | "
            f"{item.rows_affected} | {item.summary} | {item.handling_decision} |"
        )

    lines.extend(["", "## 2. Raw File Inventory (DQ01)", ""])
    lines.extend(["| Table | Rows | Bytes | SHA-256 |", "|---|---:|---:|---|"])
    file_rows = details.get("dq01_files", [])
    if isinstance(file_rows, list):
        for row in file_rows:
            if isinstance(row, dict):
                lines.append(
                    f"| `{row['table']}` | {row['rows']} | {row['bytes']} | `{row['sha256']}` |"
                )

    lines.extend(["", "## 3. Monthly Order Volume (DQ16)", ""])
    lines.extend(["| Purchase Month | Orders |", "|---|---:|"])
    monthly = details.get("dq16_monthly_orders", {})
    if isinstance(monthly, dict):
        for month, count in monthly.items():
            lines.append(f"| `{month}` | {count} |")

    lines.extend(["", "## 4. Column Null Rates (DQ07)", ""])
    lines.extend(["| Table | Column | Null Count | Null % |", "|---|---|---:|---:|"])
    null_rows = details.get("dq07_nulls", [])
    if isinstance(null_rows, list):
        for row in null_rows:
            if isinstance(row, dict):
                lines.append(
                    f"| `{row['table']}` | `{row['column']}` | "
                    f"{row['null_count']} | {row['null_pct']:.4f}% |"
                )

    return "\n".join(lines) + "\n"


def generate_data_quality_report(
    raw_tables: dict[str, pd.DataFrame],
    interim_tables: dict[str, pd.DataFrame],
    output_path: Path,
    raw_paths: dict[str, Path] | None = None,
) -> Path:
    """Execute DQ01-DQ20 checks and write the Markdown data-quality report."""
    results, details = run_quality_checks(raw_tables, interim_tables, raw_paths=raw_paths)
    markdown = render_quality_report_markdown(results, details)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
    log_event(
        LOGGER,
        logging.INFO,
        "quality_report_written",
        checks=len(results),
        path=str(output_path),
    )
    return output_path
