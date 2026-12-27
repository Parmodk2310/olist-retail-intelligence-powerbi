"""Application configuration loaded from environment variables and `.env`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed runtime settings sourced from environment variables with safe defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    pghost: str = "localhost"
    pgport: int = 5432
    pgdatabase: str = "olist_analytics"
    pguser: str = "postgres"
    pgpassword: SecretStr = Field(default=SecretStr(""))

    data_dir: Path | None = None
    docs_dir_override: Path | None = Field(default=None, alias="DOCS_DIR")
    log_level: str = "INFO"

    kaggle_username: str | None = None
    kaggle_key: SecretStr | None = None

    @field_validator("data_dir", "docs_dir_override", mode="before")
    @classmethod
    def _empty_path_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("kaggle_username", "kaggle_key", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @property
    def project_root(self) -> Path:
        """Return the repository root path."""
        return PROJECT_ROOT

    @property
    def resolved_data_dir(self) -> Path:
        """Return the active data root directory."""
        return self.data_dir if self.data_dir is not None else self.project_root / "data"

    @property
    def raw_dir(self) -> Path:
        """Return the read-only raw CSV directory."""
        return self.resolved_data_dir / "raw"

    @property
    def interim_dir(self) -> Path:
        """Return the typed/parsed interim data directory."""
        return self.resolved_data_dir / "interim"

    @property
    def processed_dir(self) -> Path:
        """Return the cleaned and validated processed data directory."""
        return self.resolved_data_dir / "processed"

    @property
    def docs_dir(self) -> Path:
        """Return the documentation directory (overridable via DOCS_DIR)."""
        return (
            self.docs_dir_override
            if self.docs_dir_override is not None
            else self.project_root / "docs"
        )

    @property
    def figures_dir(self) -> Path:
        """Return the generated figures directory."""
        return self.docs_dir / "figures"

    @property
    def sql_dir(self) -> Path:
        """Return the SQL scripts root directory."""
        return self.project_root / "sql"

    @property
    def database_url(self) -> URL:
        """Build a SQLAlchemy PostgreSQL URL without interpolating credentials into strings."""
        password = self.pgpassword.get_secret_value()
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.pguser,
            password=password if password else None,
            host=self.pghost,
            port=self.pgport,
            database=self.pgdatabase,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
