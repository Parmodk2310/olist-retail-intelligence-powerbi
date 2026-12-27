# KPI Definitions (single source of truth)

SQL, Python and DAX must all implement exactly these. Change here first, then code (log in DECISIONS.md).

Conventions: BRL; time axis = purchase date (D-04); "valid order" = status not in (`canceled`, `unavailable`) (D-02).
Label key: **Observed** / **Derived** / **Assumption** / **Simulated**.

| # | KPI | Definition | Grain/Source | Type | Edge cases |
|---|-----|-----------|--------------|------|------------|
| 1 | Total Revenue | Sum of `price` over items of valid orders | fact_order_items | Derived | Excludes freight |
| 2 | GMV | Revenue + `freight_value` | fact_order_items | Derived | |
| 3 | Delivered Revenue | Revenue where status = `delivered` | fact_order_items | Derived | Sensitivity vs #1 |
| 4 | Total Orders | Distinct `order_id` among valid orders | fact_order_items | Derived | Counted from item fact (`98,199`; excludes 8 valid zero-item orders per D-14) so product/seller slicers work |
| 5 | Average Order Value | Total Revenue / Total Orders | | Derived | Divide-by-zero returns blank |
| 6 | Unique Customers | Distinct `customer_unique_id` with a valid order | | Derived | Never `customer_id` |
| 7 | Revenue Previous Month | Revenue in prior calendar month | | Derived | |
| 8 | Revenue MoM Growth | (Rev - PrevMonth) / PrevMonth | | Derived | Blank when no prior month |
| 9 | Revenue Previous Year | Revenue in same period prior year | | Derived | Only meaningful after 12 months of data |
| 10 | Revenue YoY Growth | (Rev - PrevYear) / PrevYear | | Derived | Blank when no prior year; do not show against sparse 2016 |
| 11 | YTD Revenue | Cumulative revenue Jan 1 to selected date | | Derived | |
| 12 | Rolling 3-Month Revenue | Revenue over the trailing 3 calendar months ending at selected month | | Derived | First 2 months incomplete: flag |
| 13 | Repeat Customer Rate | Customers with 2 or more valid orders / unique customers (same filter context) | fact_orders | Derived | Expect low; this is a marketplace finding, not a bug. Confirm by query |
| 14 | Average Delivery Days | Mean of (delivered_customer_date - purchase_timestamp) in days, delivered orders only | fact_orders | Derived | Exclude null and negative durations; count excluded rows |
| 15 | Late Delivery Rate | Delivered orders where delivered date > estimated date, / delivered orders | fact_orders | Derived | Compare at date level or timestamp level: pick one, document in DECISIONS |
| 16 | Delivery Delay Days | delivered date - estimated date (negative = early) | fact_orders | Derived | |
| 17 | Average Review Score | Mean `review_score` using one review per order (D-06), **purchase date basis** (`purchase_date_key` -> `dim_date`) | fact_reviews (`is_latest_order_review`) | Derived | Same purchase-date basis applies to On-Time (`is_delivered AND is_late IS FALSE`) and Late (`is_delivered AND is_late IS TRUE`) review scores; delivered orders missing `order_delivered_customer_date` have `is_late IS NULL` and are excluded from On-Time/Late buckets |
| 18 | Category Revenue Contribution | Category revenue / total revenue in the same selected context | | Derived | Uncategorised shown, not hidden |
| 19 | Top-N Concentration | Share of revenue from top 10 products, top 10 sellers | | Derived | |
| 20 | Payment Reconciliation Gap | Sum(payment_value) - Sum(price + freight) per order, summarised | fact_payments vs items | Observed | Report count of non-zero gaps |
| 21 | RFM Scores | Recency days to reference date; Frequency = valid orders; Monetary = revenue. Quintile scores 1-5 by `NTILE`/`qcut` | per customer_unique_id | Derived | Frequency is mostly 1, so quintiles collapse: use rule-based frequency bands. Reference date = max purchase date + 1 day |
| 22 | Cohort Retention | Cohort = first-purchase month. Retention(k) = customers in cohort with a purchase in month k / cohort size | | Derived | Expect very low month-1+ retention |
| 23 | Forecast | Revenue forecast with model, horizon, interval, backtest WAPE on a 3-month holdout | monthly series (`2017-02..2018-08`) | Derived + Assumption | 19 dense months; naive, drift, linear trend, damped Holt only (D-09) |
| 24 | Scenario Revenue | Baseline forecast adjusted by stated parameters (e.g. late rate -x pts, repeat rate +y pts) | | **Simulated** | Parameters listed on page and in doc |

> **Scenario disclaimer (**Simulated**):** Scenario results are an illustration, not a forecast of real impact. The repeat-rate lift, late-order reduction and save rate are assumptions you can change. The only verified input is the baseline forecast.
> The scenario customer base is `94,990` (distinct customers with revenue orders, the same base as the RFM count), while `[Unique Customers]` is `94,983`. The 7-customer gap changes the scenario by about `0.007%` and is accepted.

## Reconciliation matrix (must be filled with real values in M5 and M8)
| KPI | SQL value | Python value | DAX/Power BI value | Diff | Status |
|-----|-----------|--------------|--------------------|------|--------|
| KPI-01 Total Revenue (all) | `13494400.74` BRL | `13494400.74` BRL | `13494400.74` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-02 GMV (all) | `15735527.03` BRL | `15735527.03` BRL | `15735527.03` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-03 Delivered Revenue (all) | `13221498.11` BRL | `13221498.11` BRL | `13221498.11` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-04 Total Orders (all, from items) | `98199` orders | `98199` orders | `98199` orders | `0` | DAX = SQL (within tol) |
| KPI-05 Average Order Value (all) | `137.42` BRL | `137.42` BRL | `137.42` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-06 Unique Customers (all, from items) | `94983` customers | `94983` customers | `94983` customers | `0` | DAX = SQL (within tol) |
| KPI-07 Revenue Prev Month (`2018-05`) | `993592.98` BRL | — (SQL/DAX) | `993592.98` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-08 Revenue MoM Growth (`2018-05`) | `-0.000726` | — (SQL/DAX) | `-0.000726` | `0.000000` | DAX = SQL (within tol) |
| KPI-09 Revenue Prev Year (`2018-05`) | `503159.19` BRL | — (SQL/DAX) | `503159.19` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-10 Revenue YoY Growth (`2018-05`) | `0.973276` | — (SQL/DAX) | `0.973276` | `0.000000` | DAX = SQL (within tol) |
| KPI-11 YTD Revenue (`2018-05`) | `4750867.51` BRL | — (SQL/DAX) | `4750867.51` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-12 Rolling 3-Month Revenue (`2018-05`) | `2967515.79` BRL | — (SQL/DAX) | `2967515.79` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-13 Repeat Customer Rate (all) | `0.030403` | `0.030403` | `0.030403` | `0.000000` | DAX = SQL (within tol) |
| KPI-14 Average Delivery Days (all) | `12.558217` days | `12.558217` days | `12.558217` days | `0.000000` | DAX = SQL (within tol) |
| KPI-15 Late Delivery Rate (all) | `0.067731` | `0.067731` | `0.067731` | `0.000000` | DAX = SQL (within tol) |
| KPI-16 Delivery Delay Days (all) | `-11.875889` days | `-11.875889` days | `-11.875889` days | `0.000000` | DAX = SQL (within tol) |
| KPI-17 Average Review Score (all) | `4.086386` | `4.086386` | `4.086386` | `0.000000` | DAX = SQL (within tol) |
| KPI-17b On-Time Review Score (all) | `4.290386` | `4.290386` | `4.290386` | `0.000000` | DAX = SQL (within tol) |
| KPI-17c Late Delivery Review Score (all) | `2.270491` | `2.270491` | `2.270491` | `0.000000` | DAX = SQL (within tol) |
| KPI-18 Category Share (`health_beauty`) | `0.093053` | — (SQL/DAX) | `0.093053` | `0.000000` | DAX = SQL (within tol) |
| KPI-19 Top-10 Products / Sellers Share | `0.033376` / `0.132038` | — (SQL/DAX) | `0.033376` | `0.000000` | DAX = SQL (within tol) |
| KPI-20 Payment Recon Net Gap (all) | `165318.88` BRL (`1349` orders) | — (SQL) | `165318.88` BRL | `0.00` | DAX = SQL (within tol) |
| KPI-21 RFM Scored Valid Customers | `94990` customers | `94990` customers | `94990` customers | `0` | DAX = SQL (within tol) |
| KPI-22 Cohort Month-1 Weighted Retention | `0.004516` | `0.004516` (exact matrix) |  | `0.000000` | Python = SQL (M6) |

### Power BI 4-Context Reconciliation Summary
- Evaluated: `92` | Passed: `92` | Failed/Missing: `0`
- Failures: None (all evaluated contexts within tolerance).

Full 4-context export (`all`, `month_2018_05`, `state_SP`, `category_health_beauty`): `powerbi/expected_kpis.csv` (`96` rows).
Tolerance: exact for counts; 0.01 BRL for revenue; 1e-6 for rates.
