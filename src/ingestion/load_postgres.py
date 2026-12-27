"""Load processed CSV tables into PostgreSQL `stg` and build the `dwh` star schema (M4)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg2
from psycopg2 import sql

from src.config import Settings, get_settings
from src.logging_setup import log_event

LOGGER = logging.getLogger("retail_analytics.warehouse")

STG_TABLE_ORDER: tuple[tuple[str, str], ...] = (
    ("orders", "orders.csv"),
    ("customers", "customers.csv"),
    ("order_items", "order_items.csv"),
    ("order_payments", "order_payments.csv"),
    ("order_reviews", "order_reviews.csv"),
    ("products", "products.csv"),
    ("sellers", "sellers.csv"),
    ("geolocation", "geolocation.csv"),
    ("category_translation", "category_translation.csv"),
    ("cleaning_log", "cleaning_log.csv"),
)


@dataclass(frozen=True)
class WarehouseVerificationSummary:
    """Reconciliation summary returned after loading and verifying M4 warehouse tables."""

    stg_counts: dict[str, int]
    dwh_counts: dict[str, int]
    item_rows_base: int
    item_rows_with_payments_view: int
    valid_revenue_base: float
    valid_revenue_with_payments_view: float
    reviews_latest_rows: int


def _connect(settings: Settings, dbname: str | None = None) -> Any:
    """Open a psycopg2 connection from Settings without logging credentials."""
    password = settings.pgpassword.get_secret_value()
    kwargs: dict[str, object] = {
        "host": settings.pghost,
        "port": settings.pgport,
        "dbname": dbname if dbname is not None else settings.pgdatabase,
        "user": settings.pguser,
    }
    if password:
        kwargs["password"] = password
    return psycopg2.connect(**kwargs)


def ensure_database_exists(settings: Settings) -> bool:
    """Create the target database if missing (never drops an existing database).

    Returns True if created, False if it already existed.
    """
    conn = _connect(settings, dbname="postgres")
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (settings.pgdatabase,))
            exists = cur.fetchone() is not None
            if exists:
                log_event(LOGGER, logging.INFO, "database_exists", database=settings.pgdatabase)
                return False
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(settings.pgdatabase)))
            log_event(LOGGER, logging.INFO, "database_created", database=settings.pgdatabase)
            return True
    finally:
        conn.close()


def _sql_files_in_dir(directory: Path) -> list[Path]:
    """Return sorted `.sql` files in a directory, failing loudly if none exist."""
    if not directory.is_dir():
        raise FileNotFoundError(f"Expected SQL directory missing: {directory}")
    files = sorted(directory.glob("*.sql"))
    if not files:
        raise FileNotFoundError(f"No .sql files found in {directory}")
    return files


def execute_sql_directory(cursor: Any, directory: Path) -> list[str]:
    """Execute every sorted `.sql` file in `directory` using the active cursor."""
    executed: list[str] = []
    for path in _sql_files_in_dir(directory):
        script = path.read_text(encoding="utf-8")
        cursor.execute(script)
        executed.append(path.name)
        log_event(
            LOGGER,
            logging.INFO,
            "sql_executed",
            file=str(path.relative_to(directory.parent)),
        )
    return executed


def _count_csv_data_rows(csv_path: Path) -> int:
    """Count data rows in a UTF-8 CSV using Python csv reader (handles quoted newlines)."""
    import csv

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        next(reader, None)  # header
        return sum(1 for _ in reader)


def copy_processed_to_staging(cursor: Any, processed_dir: Path) -> dict[str, int]:
    """Truncate `stg.*` tables and bulk-load processed CSVs via PostgreSQL COPY."""
    expected_counts: dict[str, int] = {}
    for table_name, filename in STG_TABLE_ORDER:
        csv_path = processed_dir / filename
        if not csv_path.is_file():
            raise FileNotFoundError(
                f"Missing processed file {csv_path}. Run '--stage clean' first."
            )
        expected_counts[table_name] = _count_csv_data_rows(csv_path)

    for table_name, filename in STG_TABLE_ORDER:
        csv_path = processed_dir / filename
        cursor.execute(sql.SQL("TRUNCATE TABLE stg.{};").format(sql.Identifier(table_name)))
        copy_stmt = sql.SQL(
            "COPY stg.{} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '');"
        ).format(sql.Identifier(table_name))
        with csv_path.open("r", encoding="utf-8") as handle:
            cursor.copy_expert(copy_stmt.as_string(cursor), handle)
        log_event(
            LOGGER,
            logging.INFO,
            "stg_copied",
            table=f"stg.{table_name}",
            expected_rows=expected_counts[table_name],
        )
    return expected_counts


def verify_warehouse_counts(
    cursor: Any,
    expected_stg_counts: dict[str, int],
) -> WarehouseVerificationSummary:
    """Run M4 reconciliation and fan-out assertions inside PostgreSQL."""
    stg_counts: dict[str, int] = {}
    for table_name, expected in expected_stg_counts.items():
        cursor.execute(sql.SQL("SELECT COUNT(*) FROM stg.{};").format(sql.Identifier(table_name)))
        actual = int(cursor.fetchone()[0])
        if actual != expected:
            raise RuntimeError(
                f"Staging count mismatch for stg.{table_name}: expected={expected}, actual={actual}"
            )
        stg_counts[table_name] = actual

    dwh_tables = (
        "dim_date",
        "dim_geography",
        "dim_customer",
        "dim_product",
        "dim_seller",
        "fact_order_items",
        "fact_orders",
        "fact_payments",
        "fact_reviews",
    )
    dwh_counts: dict[str, int] = {}
    for tbl in dwh_tables:
        cursor.execute(sql.SQL("SELECT COUNT(*) FROM dwh.{};").format(sql.Identifier(tbl)))
        dwh_counts[tbl] = int(cursor.fetchone()[0])

    # Fact-to-staging 1:1 count assertions
    fact_pairs = (
        ("fact_order_items", "order_items"),
        ("fact_orders", "orders"),
        ("fact_payments", "order_payments"),
        ("fact_reviews", "order_reviews"),
        ("dim_product", "products"),
        ("dim_seller", "sellers"),
    )
    for dwh_tbl, stg_tbl in fact_pairs:
        if dwh_counts[dwh_tbl] != stg_counts[stg_tbl]:
            raise RuntimeError(
                f"Warehouse count mismatch: dwh.{dwh_tbl}={dwh_counts[dwh_tbl]} vs "
                f"stg.{stg_tbl}={stg_counts[stg_tbl]}"
            )

    # Fan-out guard: joining fact_order_items to v_order_payments_agg must preserve rows & revenue
    cursor.execute(
        """
        SELECT
            COUNT(*)::BIGINT,
            COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0)::DOUBLE PRECISION
        FROM dwh.fact_order_items;
        """
    )
    base_rows, base_rev = cursor.fetchone()

    cursor.execute(
        """
        SELECT
            COUNT(*)::BIGINT,
            COALESCE(SUM(fi.price) FILTER (WHERE fi.is_revenue_order), 0)::DOUBLE PRECISION
        FROM dwh.fact_order_items AS fi
        LEFT JOIN dwh.v_order_payments_agg AS pa
          ON pa.order_id = fi.order_id;
        """
    )
    joined_rows, joined_rev = cursor.fetchone()

    if int(base_rows) != int(joined_rows):
        raise RuntimeError(
            f"Fan-out detected joining fact_order_items to v_order_payments_agg: "
            f"base_rows={base_rows}, joined_rows={joined_rows}"
        )
    if abs(float(base_rev) - float(joined_rev)) > 0.01:
        raise RuntimeError(
            f"Revenue mismatch joining fact_order_items to v_order_payments_agg: "
            f"base_rev={base_rev:.2f}, joined_rev={joined_rev:.2f}"
        )

    cursor.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM dwh.v_order_reviews_latest;")
    rev_rows, rev_distinct = cursor.fetchone()
    if int(rev_rows) != int(rev_distinct):
        raise RuntimeError(
            "v_order_reviews_latest is not 1 row per order: "
            f"rows={rev_rows}, distinct={rev_distinct}"
        )

    summary = WarehouseVerificationSummary(
        stg_counts=stg_counts,
        dwh_counts=dwh_counts,
        item_rows_base=int(base_rows),
        item_rows_with_payments_view=int(joined_rows),
        valid_revenue_base=float(base_rev),
        valid_revenue_with_payments_view=float(joined_rev),
        reviews_latest_rows=int(rev_rows),
    )
    log_event(
        LOGGER,
        logging.INFO,
        "warehouse_verified",
        item_rows=summary.item_rows_base,
        valid_revenue=round(summary.valid_revenue_base, 2),
        reviews_latest_rows=summary.reviews_latest_rows,
    )
    return summary


def run_warehouse_load(
    settings: Settings | None = None,
    *,
    create_db: bool = True,
) -> WarehouseVerificationSummary:
    """Create DB/schemas/tables if missing, load staging, build dwh, and verify M4 gates."""
    cfg = settings if settings is not None else get_settings()
    if create_db:
        ensure_database_exists(cfg)

    conn = _connect(cfg)
    try:
        with conn, conn.cursor() as cur:
            execute_sql_directory(cur, cfg.sql_dir / "ddl")
            expected_counts = copy_processed_to_staging(cur, cfg.processed_dir)
            execute_sql_directory(cur, cfg.sql_dir / "dimensions")
            execute_sql_directory(cur, cfg.sql_dir / "facts")
            execute_sql_directory(cur, cfg.sql_dir / "views")
            summary = verify_warehouse_counts(cur, expected_counts)
        return summary
    finally:
        conn.close()
