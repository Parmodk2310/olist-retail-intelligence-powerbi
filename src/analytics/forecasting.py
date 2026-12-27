"""Monthly revenue forecasting on dense months 2017-02..2018-08 (Milestone M6, D-09).

Seasonality is not estimated because 19 dense months span less than two annual cycles.
Supported models: `naive`, `drift`, `linear_trend`, `damped_holt`.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import Holt

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DENSE_START = "2017-02"
DENSE_END = "2018-08"
HOLDOUT_MONTHS = 3
FORECAST_HORIZON = 6
Z_80 = 1.281552
Z_95 = 1.959964

ALLOWED_MODELS = ("naive", "drift", "linear_trend", "damped_holt")


def prepare_dense_monthly_revenue(
    orders: pd.DataFrame,
    order_items: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate valid booked revenue by month and slice strictly to 2017-02..2018-08."""
    valid_orders = orders.loc[orders["is_revenue_order"], ["order_id", "order_purchase_timestamp"]]
    merged = order_items[["order_id", "price"]].merge(valid_orders, on="order_id", how="inner")
    merged["year_month"] = merged["order_purchase_timestamp"].dt.strftime("%Y-%m")
    monthly = (
        merged.groupby("year_month", as_index=False)["price"]
        .sum()
        .rename(columns={"price": "revenue"})
    )
    dense = (
        monthly.loc[(monthly["year_month"] >= DENSE_START) & (monthly["year_month"] <= DENSE_END)]
        .sort_values("year_month")
        .reset_index(drop=True)
    )
    dense["revenue"] = dense["revenue"].round(2)
    return dense


def _predict_series(
    train: np.ndarray,
    model_name: str,
    steps: int,
) -> tuple[np.ndarray, float]:
    """Fit one non-seasonal model on `train` and return `(forecasts, residual_sigma)`."""
    n = len(train)
    if n < 3:
        raise ValueError(f"Need at least 3 observations for forecasting, got {n}")

    h = np.arange(1, steps + 1, dtype=float)
    if model_name == "naive":
        fitted = np.roll(train, 1)
        residuals = train[1:] - fitted[1:]
        preds = np.repeat(train[-1], steps)
        sigma = float(np.std(residuals, ddof=1)) if len(residuals) > 1 else 0.0
        return preds, sigma

    if model_name == "drift":
        slope = (train[-1] - train[0]) / float(n - 1)
        preds = train[-1] + slope * h
        fitted = train[:-1] + slope
        residuals = train[1:] - fitted
        sigma = float(np.std(residuals, ddof=1)) if len(residuals) > 1 else 0.0
        return preds, sigma

    if model_name == "linear_trend":
        t_train = np.arange(n, dtype=float)
        slope, intercept = np.polyfit(t_train, train, 1)
        fitted = intercept + slope * t_train
        residuals = train - fitted
        sigma = float(np.sqrt(np.sum(residuals**2) / max(n - 2, 1)))
        t_future = np.arange(n, n + steps, dtype=float)
        preds = intercept + slope * t_future
        return preds, sigma

    if model_name == "damped_holt":
        fit = Holt(train, damped_trend=True, initialization_method="estimated").fit(optimized=True)
        preds = np.asarray(fit.forecast(steps), dtype=float)
        residuals = train - np.asarray(fit.fittedvalues, dtype=float)
        sigma = float(np.std(residuals, ddof=2)) if len(residuals) > 2 else float(np.std(residuals))
        return preds, sigma

    raise ValueError(f"Unsupported forecast model: {model_name}")


def compute_wape(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Compute Weighted Absolute Percentage Error (SUM(|e|) / SUM(|y|))."""
    denom = float(np.sum(np.abs(actual)))
    if denom == 0.0:
        return 0.0
    return float(np.sum(np.abs(actual - predicted)) / denom)


def run_forecasting(
    monthly_dense: pd.DataFrame,
    horizon: int = FORECAST_HORIZON,
    holdout_months: int = HOLDOUT_MONTHS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run 3-month holdout backtest and forward forecast for all 4 D-09 models."""
    values = monthly_dense["revenue"].to_numpy(dtype=float)
    months = monthly_dense["year_month"].tolist()
    if len(values) <= holdout_months + 3:
        raise ValueError("Not enough dense months to evaluate holdout backtest.")

    train_vals = values[:-holdout_months]
    test_vals = values[-holdout_months:]
    test_months = months[-holdout_months:]

    backtest_rows: list[dict[str, object]] = []
    model_wape: dict[str, float] = {}
    for model_name in ALLOWED_MODELS:
        preds, _ = _predict_series(train_vals, model_name, steps=holdout_months)
        wape = compute_wape(test_vals, preds)
        mae = float(np.mean(np.abs(test_vals - preds)))
        rmse = float(np.sqrt(np.mean((test_vals - preds) ** 2)))
        model_wape[model_name] = round(wape, 6)
        for ym, actual_v, pred_v in zip(test_months, test_vals, preds, strict=True):
            backtest_rows.append(
                {
                    "year_month": ym,
                    "model_name": model_name,
                    "actual_revenue": round(float(actual_v), 2),
                    "predicted_revenue": round(float(pred_v), 2),
                    "abs_error": round(float(abs(actual_v - pred_v)), 2),
                    "wape": round(wape, 6),
                    "mae": round(mae, 2),
                    "rmse": round(rmse, 2),
                }
            )

    best_model = min(ALLOWED_MODELS, key=lambda m: model_wape[m])
    last_period = pd.Period(months[-1], freq="M")
    future_months = [str(last_period + k) for k in range(1, horizon + 1)]

    forecast_rows: list[dict[str, object]] = []
    for model_name in ALLOWED_MODELS:
        is_best = model_name == best_model
        for ym, actual_v in zip(months, values, strict=True):
            forecast_rows.append(
                {
                    "year_month": ym,
                    "model_name": model_name,
                    "series_type": "historical",
                    "actual_revenue": round(float(actual_v), 2),
                    "point_forecast": None,
                    "lower_80": None,
                    "upper_80": None,
                    "lower_95": None,
                    "upper_95": None,
                    "backtest_wape": model_wape[model_name],
                    "is_best_model": is_best,
                }
            )

        preds, sigma = _predict_series(values, model_name, steps=horizon)
        for step_idx, (ym, pt) in enumerate(zip(future_months, preds, strict=True), start=1):
            # Uncertainty grows with sqrt(h) for random-walk/ETS/residual intervals
            step_sigma = sigma * np.sqrt(float(step_idx))
            pt_clipped = max(float(pt), 0.0)
            l80 = max(pt_clipped - Z_80 * step_sigma, 0.0)
            u80 = pt_clipped + Z_80 * step_sigma
            l95 = max(pt_clipped - Z_95 * step_sigma, 0.0)
            u95 = pt_clipped + Z_95 * step_sigma
            forecast_rows.append(
                {
                    "year_month": ym,
                    "model_name": model_name,
                    "series_type": "forecast",
                    "actual_revenue": None,
                    "point_forecast": round(pt_clipped, 2),
                    "lower_80": round(l80, 2),
                    "upper_80": round(u80, 2),
                    "lower_95": round(l95, 2),
                    "upper_95": round(u95, 2),
                    "backtest_wape": model_wape[model_name],
                    "is_best_model": is_best,
                }
            )

    return pd.DataFrame(forecast_rows), pd.DataFrame(backtest_rows)


def run_rolling_origin_backtest(
    monthly_dense: pd.DataFrame,
    min_train_months: int = 10,
    horizon: int = HOLDOUT_MONTHS,
) -> pd.DataFrame:
    """Evaluate all 4 D-09 models across expanding rolling-origin 3-month folds."""
    values = monthly_dense["revenue"].to_numpy(dtype=float)
    months = monthly_dense["year_month"].tolist()
    if len(values) < min_train_months + horizon:
        raise ValueError(
            f"Need >= {min_train_months + horizon} months for rolling backtest, got {len(values)}"
        )

    rows: list[dict[str, object]] = []
    for cutoff in range(min_train_months, len(values) - horizon + 1):
        origin_month = months[cutoff - 1]
        train_vals = values[:cutoff]
        test_vals = values[cutoff : cutoff + horizon]
        test_months = months[cutoff : cutoff + horizon]

        for model_name in ALLOWED_MODELS:
            preds, _ = _predict_series(train_vals, model_name, steps=horizon)
            fold_wape = compute_wape(test_vals, preds)
            for h_step, (ym, actual_v, pred_v) in enumerate(
                zip(test_months, test_vals, preds, strict=True), start=1
            ):
                rows.append(
                    {
                        "origin_month": origin_month,
                        "train_months": cutoff,
                        "horizon_step": h_step,
                        "year_month": ym,
                        "model_name": model_name,
                        "actual_revenue": round(float(actual_v), 2),
                        "predicted_revenue": round(float(pred_v), 2),
                        "abs_error": round(float(abs(actual_v - pred_v)), 2),
                        "fold_wape": round(fold_wape, 6),
                    }
                )

    df = pd.DataFrame(rows)
    pooled = df.groupby("model_name", as_index=False).agg(
        total_abs_error=("abs_error", "sum"),
        total_actual=("actual_revenue", "sum"),
    )
    pooled["pooled_rolling_wape"] = (pooled["total_abs_error"] / pooled["total_actual"]).round(6)
    return df.merge(pooled[["model_name", "pooled_rolling_wape"]], on="model_name", how="left")


def plot_forecast(forecast_df: pd.DataFrame, output_path: Path) -> Path:
    """Plot historical dense revenue and best-model forecast with 80%/95% intervals."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    best = forecast_df.loc[forecast_df["is_best_model"]].sort_values("year_month")
    hist = best.loc[best["series_type"] == "historical"]
    fut = best.loc[best["series_type"] == "forecast"]
    model_name = str(best["model_name"].iloc[0])
    wape_pct = float(best["backtest_wape"].iloc[0]) * 100.0

    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(
        hist["year_month"],
        hist["actual_revenue"] / 1000.0,
        marker="o",
        color="#1f4e78",
        label="Observed Dense Monthly Revenue (2017-02..2018-08)",
    )
    ax.plot(
        fut["year_month"],
        fut["point_forecast"] / 1000.0,
        marker="s",
        linestyle="--",
        color="#d95f02",
        label=f"Forecast ({model_name}, 3M Holdout WAPE={wape_pct:.2f}%)",
    )
    ax.fill_between(
        fut["year_month"],
        fut["lower_95"] / 1000.0,
        fut["upper_95"] / 1000.0,
        color="#fdb863",
        alpha=0.25,
        label="95% Interval",
    )
    ax.fill_between(
        fut["year_month"],
        fut["lower_80"] / 1000.0,
        fut["upper_80"] / 1000.0,
        color="#fdb863",
        alpha=0.45,
        label="80% Interval",
    )
    ax.set_ylabel("Revenue (Thousands BRL)")
    ax.set_title("Monthly Revenue Forecast & Uncertainty (Non-Seasonal D-09)")
    plt.xticks(rotation=45, ha="right")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path
