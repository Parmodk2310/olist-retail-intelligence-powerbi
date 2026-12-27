"""Unit tests for Milestone M6 analytics modules (RFM, cohorts, delivery, forecast, scenarios)."""

from __future__ import annotations

import pandas as pd

from src.analytics.cohorts import compute_cohort_retention
from src.analytics.delivery import analyze_delivery_delays
from src.analytics.forecasting import (
    ALLOWED_MODELS,
    run_forecasting,
    run_rolling_origin_backtest,
)
from src.analytics.python_kpis import compute_headline_kpis
from src.analytics.rfm import compute_rfm
from src.analytics.scenarios import build_simulated_scenarios
from src.cleaning.cleaner import clean_all_tables
from src.ingestion.raw_loader import parse_raw_to_interim
from tests.unit.test_ingestion_and_dq import _sample_raw_tables


def test_rfm_uses_banded_frequency_and_partitions_all_valid_customers() -> None:
    """RFM uses rule-based frequency bands and assigns every valid customer a segment."""
    interim = parse_raw_to_interim(_sample_raw_tables())
    cleaned, _ = clean_all_tables(interim)
    # Add extra customers so qcut(5) has >= 5 distinct customers
    extra_orders = pd.DataFrame(
        {
            "order_id": ["o4", "o5", "o6", "o7"],
            "customer_id": ["c4", "c5", "c6", "c7"],
            "order_status": ["delivered"] * 4,
            "order_purchase_timestamp": pd.to_datetime(
                ["2018-01-20", "2018-02-01", "2018-03-01", "2018-04-01"]
            ),
            "order_approved_at": pd.to_datetime(
                ["2018-01-20", "2018-02-01", "2018-03-01", "2018-04-01"]
            ),
            "order_delivered_carrier_date": pd.to_datetime(
                ["2018-01-21", "2018-02-02", "2018-03-02", "2018-04-02"]
            ),
            "order_delivered_customer_date": pd.to_datetime(
                ["2018-01-25", "2018-02-05", "2018-03-05", "2018-04-05"]
            ),
            "order_estimated_delivery_date": pd.to_datetime(
                ["2018-01-30", "2018-02-10", "2018-03-10", "2018-04-10"]
            ),
            "is_revenue_order": [True] * 4,
            "is_delivered": [True] * 4,
            "is_valid_delivery_duration": [True] * 4,
            "has_date_anomaly": [False] * 4,
            "is_analysis_window": [True] * 4,
            "is_dense_month": [True] * 4,
        }
    )
    extra_cust = pd.DataFrame(
        {
            "customer_id": ["c4", "c5", "c6", "c7"],
            "customer_unique_id": ["u4", "u5", "u6", "u7"],
            "customer_zip_code_prefix": ["01001"] * 4,
            "customer_city": ["sao paulo"] * 4,
            "customer_state": ["SP"] * 4,
            "customer_city_normalized": ["sao paulo"] * 4,
        }
    )
    extra_items = pd.DataFrame(
        {
            "order_id": ["o4", "o5", "o6", "o7"],
            "order_item_id": [1, 1, 1, 1],
            "product_id": ["p1"] * 4,
            "seller_id": ["s1"] * 4,
            "shipping_limit_date": pd.to_datetime(["2018-04-02"] * 4),
            "price": [10.0, 20.0, 30.0, 40.0],
            "freight_value": [5.0] * 4,
        }
    )
    orders = pd.concat([cleaned["orders"], extra_orders], ignore_index=True)
    customers = pd.concat([cleaned["customers"], extra_cust], ignore_index=True)
    items = pd.concat(
        [
            cleaned["order_items"][
                [
                    "order_id",
                    "order_item_id",
                    "product_id",
                    "seller_id",
                    "shipping_limit_date",
                    "price",
                    "freight_value",
                ]
            ],
            extra_items,
        ],
        ignore_index=True,
    )

    rfm, summary = compute_rfm(orders, items, customers)
    assert len(rfm) == 5  # u1 (2 valid orders), u4, u5, u6, u7 (u2 was canceled)
    assert int(rfm.loc[rfm["customer_unique_id"] == "u1", "f_score"].iloc[0]) == 3
    assert rfm.loc[rfm["customer_unique_id"] == "u1", "frequency_band"].iloc[0] == "2_orders"
    assert int(summary["customers"].sum()) == len(rfm)


def test_forecast_backtest_models_horizon_and_intervals() -> None:
    """Forecasting evaluates 4 non-seasonal D-09 models, computes WAPE, and brackets intervals."""
    months = pd.period_range("2017-02", "2018-08", freq="M").astype(str)
    dense = pd.DataFrame(
        {
            "year_month": months,
            "revenue": [250_000.0 + i * 35_000.0 for i in range(len(months))],
        }
    )
    forecast_df, backtest_df = run_forecasting(dense, horizon=6, holdout_months=3)
    rolling_df = run_rolling_origin_backtest(dense, min_train_months=10, horizon=3)
    assert len(rolling_df) == 7 * 3 * 4
    assert (rolling_df["pooled_rolling_wape"] >= 0.0).all()

    assert tuple(backtest_df["model_name"].unique()) == ALLOWED_MODELS
    assert len(backtest_df) == 4 * 3
    assert (backtest_df["wape"] >= 0.0).all()

    future = forecast_df.loc[forecast_df["series_type"] == "forecast"]
    assert len(future) == 4 * 6
    assert (future["lower_95"] <= future["lower_80"]).all()
    assert (future["lower_80"] <= future["point_forecast"]).all()
    assert (future["point_forecast"] <= future["upper_80"]).all()
    assert (future["upper_80"] <= future["upper_95"]).all()

    kpis = {
        "average_order_value": 137.42,
        "late_delivery_rate": 0.067731,
        "repeat_customer_rate": 0.030403,
    }
    scenarios = build_simulated_scenarios(forecast_df, kpis, total_valid_customers=94990)
    assert (scenarios["data_label"] == "Simulated").all()
    assert len(scenarios) == 4

    from src.analytics.scenarios import compute_expected_scenarios

    exp_scn = compute_expected_scenarios(
        baseline_forecast_brl=5093160.60,
        valid_revenue=13494400.74,
        valid_orders=98199,
        valid_customer_base=94990,
    )
    assert len(exp_scn) == 6
    assert (exp_scn["data_label"] == "Simulated, assumption-driven").all()
    by_case = exp_scn.set_index("case_id")
    assert by_case.loc["SCN-VAL-01", "expected_uplift_brl"] == 0.0
    assert by_case.loc["SCN-VAL-01", "expected_projected_revenue_brl"] == 5093160.60
    assert (
        by_case.loc["SCN-VAL-06", "expected_uplift_brl"]
        == by_case.loc["SCN-VAL-04", "expected_uplift_brl"]
    )
    assert (
        by_case.loc["SCN-VAL-02", "expected_uplift_brl"]
        > by_case.loc["SCN-VAL-04", "expected_uplift_brl"]
    )


def test_cohorts_delivery_and_python_kpis_on_sample() -> None:
    """Cohort matrix, delivery breakdown, and Python KPIs run cleanly on synthetic data."""
    interim = parse_raw_to_interim(_sample_raw_tables())
    cleaned, _ = clean_all_tables(interim)
    cohorts = compute_cohort_retention(cleaned["orders"], cleaned["customers"])
    assert not cohorts.empty
    assert (cohorts.loc[cohorts["month_offset"] == 0, "retention_rate"] == 1.0).all()

    delivery = analyze_delivery_delays(
        cleaned["orders"],
        cleaned["order_items"],
        cleaned["products"],
        cleaned["order_reviews"],
        cleaned["customers"],
    )
    assert {"by_state", "by_seller", "by_category", "by_order_size", "review_by_lateness"} == set(
        delivery.keys()
    )

    kpis = compute_headline_kpis(cleaned)
    assert kpis["total_revenue"] == 300.0
    assert kpis["total_orders"] == 2
