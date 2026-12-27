"""Shared domain constants and deterministic text normalization helpers."""

from __future__ import annotations

import unicodedata

import pandas as pd

BRAZIL_STATE_CODES = frozenset(
    {
        "AC",
        "AL",
        "AP",
        "AM",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MT",
        "MS",
        "MG",
        "PA",
        "PB",
        "PR",
        "PE",
        "PI",
        "RJ",
        "RN",
        "RS",
        "RO",
        "RR",
        "SC",
        "SP",
        "SE",
        "TO",
    }
)
ACCEPTED_ORDER_STATUSES = frozenset(
    {
        "delivered",
        "shipped",
        "canceled",
        "unavailable",
        "invoiced",
        "processing",
        "created",
        "approved",
    }
)
ACCEPTED_PAYMENT_TYPES = frozenset(
    {"credit_card", "boleto", "voucher", "debit_card", "not_defined"}
)
EXCLUDED_REVENUE_STATUSES = frozenset({"canceled", "unavailable"})

# Approximate geographic bounding box for Brazil (inclusive with small coastal margin)
BRAZIL_LAT_MIN, BRAZIL_LAT_MAX = -34.0, 6.0
BRAZIL_LNG_MIN, BRAZIL_LNG_MAX = -74.5, -32.0

# D-08 analysis window bounds (inclusive YYYY-MM strings)
ANALYSIS_WINDOW_START = "2017-01"
ANALYSIS_WINDOW_END = "2018-08"
DENSE_WINDOW_START = "2017-02"
DENSE_WINDOW_END = "2018-08"


def normalize_city_name(value: str) -> str:
    """Lowercase, strip accents, and collapse internal whitespace for one city name."""
    collapsed = " ".join(value.strip().lower().split())
    decomposed = unicodedata.normalize("NFKD", collapsed)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_city_series(series: pd.Series) -> pd.Series:
    """Normalize a city Series via unique-value mapping while preserving NA values."""
    unique_vals = series.dropna().astype(str).unique()
    mapping = {raw: normalize_city_name(raw) for raw in unique_vals}
    mapped = series.astype("string").map(mapping)
    return mapped.astype("string")
