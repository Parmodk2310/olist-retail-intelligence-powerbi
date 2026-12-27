"""Simulated what-if revenue scenarios with explicit invented parameters (Milestone M6, KPI #24)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import PROJECT_ROOT, Settings
from src.ingestion.load_postgres import _connect

DEFAULT_HORIZON_SHARE: float = 6.0 / 20.0
DEFAULT_POWERBI_SCENARIO_CASES: tuple[tuple[str, float, float, float], ...] = (
    ("SCN-VAL-01", 0.0, 0.0, 0.2),
    ("SCN-VAL-02", 2.0, 2.0, 0.2),
    ("SCN-VAL-03", 5.0, 5.0, 0.2),
    ("SCN-VAL-04", 2.0, 0.0, 0.2),
    ("SCN-VAL-05", 0.0, 2.0, 0.2),
    ("SCN-VAL-06", 2.0, 2.0, 0.0),
)


@dataclass(frozen=True)
class _ScenarioSpec:
    scenario_id: str
    scenario_name: str
    late_rate_reduction_pp: float
    repeat_rate_lift_pp: float
    late_save_repurchase_prob_assumed: float
    notes: str


def build_simulated_scenarios(
    forecast_df: pd.DataFrame,
    headline_kpis: dict[str, float | int],
    *,
    total_valid_customers: int = 94990,
) -> pd.DataFrame:
    """Build a transparent Simulated scenario table over the 6-month baseline forecast.

    Every parameter is explicitly listed and `data_label` is locked to `'Simulated'`.
    """
    best_future = forecast_df.loc[
        forecast_df["is_best_model"] & (forecast_df["series_type"] == "forecast")
    ]
    baseline_rev = round(float(best_future["point_forecast"].sum()), 2)
    horizon_months = len(best_future)
    best_model = str(best_future["model_name"].iloc[0])

    aov = float(headline_kpis["average_order_value"])
    baseline_late = float(headline_kpis["late_delivery_rate"])
    baseline_repeat = float(headline_kpis["repeat_customer_rate"])
    baseline_orders_horizon = baseline_rev / aov if aov > 0 else 0.0

    # Invented scenario parameters (explicitly labelled Simulated per KPI #24)
    specs = (
        _ScenarioSpec(
            scenario_id="SCN-00",
            scenario_name="Baseline Forecast (No Intervention)",
            late_rate_reduction_pp=0.0,
            repeat_rate_lift_pp=0.0,
            late_save_repurchase_prob_assumed=0.0,
            notes="Point forecast sum from best D-09 backtest model.",
        ),
        _ScenarioSpec(
            scenario_id="SCN-01",
            scenario_name="Conservative Logistics + CRM Lift",
            late_rate_reduction_pp=1.0,
            repeat_rate_lift_pp=0.5,
            late_save_repurchase_prob_assumed=0.15,
            notes="Simulated: -1.0 pp late rate (15% repurchase save) + +0.5 pp repeat rate.",
        ),
        _ScenarioSpec(
            scenario_id="SCN-02",
            scenario_name="Moderate Logistics + CRM Lift",
            late_rate_reduction_pp=2.0,
            repeat_rate_lift_pp=1.0,
            late_save_repurchase_prob_assumed=0.20,
            notes="Simulated: -2.0 pp late rate (20% repurchase save) + +1.0 pp repeat rate.",
        ),
        _ScenarioSpec(
            scenario_id="SCN-03",
            scenario_name="Ambitious Logistics + Loyalty Lift",
            late_rate_reduction_pp=3.0,
            repeat_rate_lift_pp=2.0,
            late_save_repurchase_prob_assumed=0.25,
            notes="Simulated: -3.0 pp late rate (25% repurchase save) + +2.0 pp repeat rate.",
        ),
    )

    rows: list[dict[str, object]] = []
    for sp in specs:
        late_red = sp.late_rate_reduction_pp / 100.0
        repeat_lift = sp.repeat_rate_lift_pp / 100.0
        save_prob = sp.late_save_repurchase_prob_assumed

        # Incremental orders from repeat lift (scaled to horizon) plus prevented late churn
        horizon_scale = float(horizon_months) / 20.0
        repeat_inc_orders = float(total_valid_customers) * repeat_lift * horizon_scale
        late_saved_orders = baseline_orders_horizon * late_red * save_prob
        inc_orders = round(repeat_inc_orders + late_saved_orders, 1)
        inc_rev = round(inc_orders * aov, 2)
        proj_rev = round(baseline_rev + inc_rev, 2)
        delta_pct = round((inc_rev / baseline_rev) * 100.0, 2) if baseline_rev > 0 else 0.0

        rows.append(
            {
                "scenario_id": sp.scenario_id,
                "scenario_name": sp.scenario_name,
                "data_label": "Simulated",
                "forecast_model": best_model,
                "horizon_months": horizon_months,
                "baseline_forecast_revenue_brl": baseline_rev,
                "baseline_aov_brl": round(aov, 2),
                "baseline_late_rate": round(baseline_late, 6),
                "baseline_repeat_rate": round(baseline_repeat, 6),
                "late_rate_reduction_pp": sp.late_rate_reduction_pp,
                "repeat_rate_lift_pp": sp.repeat_rate_lift_pp,
                "late_save_repurchase_prob_assumed": save_prob,
                "incremental_orders_assumed": inc_orders,
                "incremental_revenue_brl": inc_rev,
                "projected_revenue_brl": proj_rev,
                "delta_pct": delta_pct,
                "notes": sp.notes,
            }
        )
    return pd.DataFrame(rows)


def compute_expected_scenarios(
    baseline_forecast_brl: float,
    valid_revenue: float,
    valid_orders: int,
    valid_customer_base: int,
    *,
    horizon_share: float = DEFAULT_HORIZON_SHARE,
    cases: Sequence[tuple[str, float, float, float]] = DEFAULT_POWERBI_SCENARIO_CASES,
) -> pd.DataFrame:
    """Compute exact expected Power BI Page 7 Uplift and Projected Revenue per parameter case.

    Matches DAX `[Simulated Scenario Uplift BRL]` and `[Simulated Projected Revenue]`
    using unrounded `aov = valid_revenue / valid_orders`. Every row is labelled
    `"Simulated, assumption-driven"`.
    """
    if valid_orders <= 0:
        raise ValueError(f"valid_orders must be positive, got {valid_orders}")

    aov = float(valid_revenue) / float(valid_orders)
    horizon_rev = float(baseline_forecast_brl)
    rows: list[dict[str, object]] = []

    for case_id, repeat_lift_pp, late_reduction_pp, save_rate in cases:
        repeat_lift_orders = float(valid_customer_base) * (repeat_lift_pp / 100.0) * horizon_share
        late_saved_orders = (horizon_rev / aov) * (late_reduction_pp / 100.0) * save_rate
        uplift_brl = (repeat_lift_orders + late_saved_orders) * aov
        projected_brl = horizon_rev + uplift_brl

        rows.append(
            {
                "case_id": case_id,
                "repeat_lift_pp": float(repeat_lift_pp),
                "late_reduction_pp": float(late_reduction_pp),
                "late_save_rate": float(save_rate),
                "baseline_forecast_brl": round(horizon_rev, 2),
                "customer_base": int(valid_customer_base),
                "aov_brl": round(aov, 6),
                "horizon_share": round(horizon_share, 6),
                "expected_uplift_brl": round(uplift_brl, 2),
                "expected_projected_revenue_brl": round(projected_brl, 2),
                "data_label": "Simulated, assumption-driven",
            }
        )

    return pd.DataFrame(rows)


def export_expected_scenarios_from_warehouse(
    settings: Settings | None = None,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """Query `olist_retail` warehouse inputs and write `powerbi/expected_scenarios.csv`."""
    cfg = settings if settings is not None else Settings()
    out_csv = (
        output_path
        if output_path is not None
        else PROJECT_ROOT / "powerbi" / "expected_scenarios.csv"
    )

    conn = _connect(cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(SUM(point_forecast), 0)
                FROM dwh.forecast_monthly
                WHERE series_type = 'forecast' AND is_best_model
                """
            )
            baseline_forecast_brl = float(cur.fetchone()[0])

            cur.execute(
                """
                SELECT
                    COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0),
                    COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order)
                FROM dwh.fact_order_items
                """
            )
            valid_revenue_raw, valid_orders_raw = cur.fetchone()
            valid_revenue = float(valid_revenue_raw)
            valid_orders = int(valid_orders_raw)

            cur.execute(
                """
                SELECT COUNT(DISTINCT customer_key)
                FROM dwh.fact_orders
                WHERE is_revenue_order
                """
            )
            valid_customer_base = int(cur.fetchone()[0])
    finally:
        conn.close()

    df = compute_expected_scenarios(
        baseline_forecast_brl=baseline_forecast_brl,
        valid_revenue=valid_revenue,
        valid_orders=valid_orders,
        valid_customer_base=valid_customer_base,
    )
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False, lineterminator="\n")
    return df


if __name__ == "__main__":
    exported = export_expected_scenarios_from_warehouse()
    print(f"Exported {len(exported)} scenario rows to powerbi/expected_scenarios.csv")
