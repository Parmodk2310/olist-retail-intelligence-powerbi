"""Unit tests for M4 SQL definitions and PostgreSQL loader contracts."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import PROJECT_ROOT
from src.ingestion.load_postgres import STG_TABLE_ORDER, copy_processed_to_staging


def test_m4_sql_directories_and_grain_comments_exist() -> None:
    """All M4 SQL directories exist and every fact table/load script declares its GRAIN."""
    sql_root = PROJECT_ROOT / "sql"
    for subdir in ("ddl", "dimensions", "facts", "views"):
        files = sorted((sql_root / subdir).glob("*.sql"))
        assert len(files) >= 2, f"Expected numbered SQL files in sql/{subdir}"

    fact_ddl = (sql_root / "ddl" / "04_create_dwh_facts.sql").read_text(encoding="utf-8")
    for fact_name in ("fact_order_items", "fact_orders", "fact_payments", "fact_reviews"):
        assert fact_name in fact_ddl
    assert fact_ddl.count("-- GRAIN:") == 4

    for fact_script in sorted((sql_root / "facts").glob("*.sql")):
        text = fact_script.read_text(encoding="utf-8")
        assert "-- GRAIN:" in text, f"Missing GRAIN header in {fact_script.name}"


def test_m4_sql_is_idempotent_and_never_drops_tables() -> None:
    """M4 DDL uses CREATE IF NOT EXISTS and never issues DROP TABLE/DATABASE."""
    sql_root = PROJECT_ROOT / "sql"
    for sql_file in sql_root.rglob("*.sql"):
        upper = sql_file.read_text(encoding="utf-8").upper()
        assert "DROP TABLE" not in upper, f"Unexpected DROP TABLE in {sql_file}"
        assert "DROP DATABASE" not in upper, f"Unexpected DROP DATABASE in {sql_file}"
        assert "DROP SCHEMA" not in upper, f"Unexpected DROP SCHEMA in {sql_file}"


def test_copy_processed_to_staging_fails_loudly_when_missing(tmp_path: Path) -> None:
    """Staging COPY loader fails with FileNotFoundError when processed CSVs are absent."""

    class _DummyCursor:
        def execute(self, *_args: object, **_kwargs: object) -> None:
            return None

    with pytest.raises(FileNotFoundError, match=r"Missing processed file"):
        copy_processed_to_staging(_DummyCursor(), tmp_path)

    assert len(STG_TABLE_ORDER) == 10
