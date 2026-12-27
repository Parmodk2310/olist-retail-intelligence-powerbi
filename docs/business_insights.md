# Business Insights & Findings

**Dataset:** Olist Brazilian E-Commerce (September 2016–October 2018, currency: BRL)  
**Scope:** Revenue only (item price or item price plus customer shipping). No product cost, carrier cost, or fee data exists, so profit cannot be measured.

> **Statement Labels:**
> - **Observed:** Directly counted or measured from the data.
> - **Derived:** Computed metric, customer group, retention rate, or forecast error test verified across SQL, Python, and Power BI DAX.
> - **Assumption:** Parameter chosen by judgment rather than measured.
> - **Simulated:** What-if result driven by user-controlled slider assumptions.

---

## Headline Snapshot (**Derived** / **Observed**)

| Metric | Value | Source |
|---|---:|---|
| Total Revenue (valid item price) | `13,494,400.74 BRL` | [01_headline_kpis.csv](../sql/kpis/results/01_headline_kpis.csv) |
| Total Order Value incl. Customer Shipping (GMV) | `15,735,527.03 BRL` | [01_headline_kpis.csv](../sql/kpis/results/01_headline_kpis.csv) |
| Delivered Revenue | `13,221,498.11 BRL` | [01_headline_kpis.csv](../sql/kpis/results/01_headline_kpis.csv) |
| Valid Orders (with items / all valid orders) | `98,199` / `98,207` | [DECISIONS.md](DECISIONS.md) (D-14) |
| Unique Customers (with items / all valid orders) | `94,983` / `94,990` | [01_headline_kpis.csv](../sql/kpis/results/01_headline_kpis.csv), [expected_kpis.csv](../powerbi/expected_kpis.csv) |
| Average Order Value | `137.42 BRL` | [01_headline_kpis.csv](../sql/kpis/results/01_headline_kpis.csv) |
| Repeat Customer Rate | `3.04%` (`0.030403`) | [04_customer_repeat_and_rfm.csv](../sql/kpis/results/04_customer_repeat_and_rfm.csv) |
| Next-Month (Month-1) Return Rate | `0.45%` (`0.4516%` overall) | [expected_kpis.csv](../powerbi/expected_kpis.csv) |
| Average Delivery Time | `12.56` days | [01_headline_kpis.csv](../sql/kpis/results/01_headline_kpis.csv) |
| Late Delivery Rate (known delivery date) | `6.77%` (`6,534 / 96,470`) | [06_delivery_and_reviews.csv](../sql/kpis/results/06_delivery_and_reviews.csv) |
| Average Review Score (all / on-time / late) | `4.09` / `4.29` / `2.27` | [06_delivery_and_reviews.csv](../sql/kpis/results/06_delivery_and_reviews.csv) (`delivery_review_by_lateness.csv` after `--stage analytics`) |

---

## Five Main Findings

### 1. Almost all buyers purchase only once (**Derived**)
- **Numbers:** Across `94,990` valid customers, `92,102` (`96.96%`) placed 1 order and `2,888` (`3.04%`) placed 2 or more orders. Across all `94,990` buyers, `429` returned in Month 1 (`0.4516%`, reported as `KPI-22`; `429 / 94,698 = 0.4530%` across the 21 cohorts with Month-1 rows in SQL, and `427 / 88,488 = 0.4826%` across the `2017-01`–`2018-07` groups shown on the Cohorts page). The best `100+` buyer group shown is `2017-10` at `0.71%` (`31` of `4,392` buyers). Two higher-spend one-time groups (`14,720` recent high-spend averaging `267.98 BRL` = `29.23%` of revenue; `14,009` older high-spend averaging `278.02 BRL` = `28.86%` of revenue) bring in `58.09%` of total revenue (`rfm_segment_summary.csv`).
- **What a business could do:** Test targeted follow-ups on recent higher-spend one-time buyers (`14,720` people) instead of running blanket discounts across low-spend groups.
- **What the data does not prove:** That high past spend proves these buyers would come back if contacted, or that retention emails/coupons work on this marketplace (no campaign history exists).

### 2. Late deliveries match sharply lower review scores (**Observed**)
- **Numbers:** Across `96,470` delivered orders with known delivery timestamps, `6,534` orders (`6.77%`) arrived after the promised calendar date (overall average delay is `-11.88` days, meaning orders arrive ~12 days early on average). Reviewed **Late** orders (`6,381`) average `2.27` stars (`53.77%` 1-star, `16.53%` 5-star) vs. `4.29` stars (`6.62%` 1-star, `62.27%` 5-star) for **On-Time** orders (`89,443`). Among states with at least `300` delivered orders, late delivery rates range from `4.04%` (`PR`), `4.49%` (`SP`), and `4.58%` (`MG`) up to `12.11%` (`RJ`), `13.74%` (`CE`), `15.18%` (`SE`), `17.36%` (`MA`), and `21.41%` (`AL`).
- **What a business could do:** Review carrier transit times, seller handoff cutoffs, and delivery promises for shipments heading to high-late corridors (`RJ` and the Northeast).
- **What the data does not prove:** That fixing late deliveries *causes* higher scores (for instance, low stock or damaged parcels can cause both delays and 1-star reviews) or that better review scores create repeat purchases.

### 3. Sales concentrate in São Paulo and credit cards, while product demand is spread thin (**Observed** / **Derived**)
- **Numbers:** Buyer state **São Paulo (`SP`)** accounts for `5,165,781.70 BRL` (`38.28%` of revenue) and `41,130` orders (`41.88%` of valid orders with items), with smaller orders (`125.60 BRL` vs. `137.42 BRL` overall) and faster shipping (`8.76` days vs. `12.56` overall). Across valid payment records (`data/processed/order_payments.csv`), **credit cards** carry `78.47%` (`12,350,042.56 BRL`), **boleto** `17.96%` (`2,826,802.30 BRL`), **vouchers** `2.22%`, and **debit cards** `1.35%`. Orders with `10` card installments average `416.44 BRL` (item price + shipping) vs. `120.56 BRL` for `1`-payment orders. Across `72` category groups, top `5` categories make up `39.82%` (`health_beauty` leads at `9.31%` / `1,255,695.13 BRL`), while top `10` individual products share only `3.34%` (`top 10 sellers` share `13.20%`).
  - *Payment reconciliation check (`D-15`):* Across all `99,441` orders, total payments minus item+shipping value is `+165,318.88 BRL` across `1,349` non-zero orders. Nearly all of that difference (`162,591.95 BRL`) comes from **`775` zero-item orders** (`767` canceled/unavailable orders = `161,676.89 BRL` plus `8` valid zero-item orders = `915.06 BRL`). Among orders that actually have items, the remaining net gap is `+2,726.93 BRL` (`261` orders differing by more than `0.05 BRL`).
- **What a business could do:** Keep credit-card installment checkout reliable while spreading regional warehouse stock outside `SP`.
- **What the data does not prove:** That offering installments causes larger baskets (customers may choose installments simply because an item already costs more) or which states/categories earn the highest profit (costs and payment fees are absent).

### 4. Early-2018 percentage growth looks huge because early 2017 was tiny (**Derived**)
- **Numbers:** Active sales span `2017-01` to `2018-08` (`20` months covering `99.70%` of valid orders). Monthly revenue grew from `120,098.27 BRL` in `2017-01` (`787` orders) to a peak in `2017-11` (`1,003,862.14 BRL`, `7,421` orders), then leveled near `848.86K`–`993.59K BRL` during `2018-03`–`2018-08` (`2018-08` = `848,860.10 BRL`). That tiny `2017-01` base makes `2018-01` look like `+687.2%` year-over-year growth, whereas by `2018-08` year-over-year growth cooled to `+49.38%` (`-3.32%` vs. `2018-07`).
- **What a business could do:** Follow absolute monthly totals and trailing 3-month revenue (`2,590,169.90 BRL` ending `2018-08`) rather than early-year percentage multiples.
- **What the data does not prove:** Why sales leveled off in 2018 (ad budgets and marketplace competition are not recorded).

### 5. Repeating the last month beat every trend forecast on past tests; Page 7 scenarios are *Simulated* (**Derived** / **Simulated**)
- **Numbers:** Across `19` full months (`2017-02`–`2018-08`), repeating the last month (`naive`) beat every trend model tested:
  - **3-month test (`2018-06`–`2018-08`) average error:** `naive = 15.00%` vs. `drift = 26.55%`, `damped_holt = 28.68%`, and `linear_trend = 35.12%` (`forecast_backtest.csv`).
  - **7-round rolling test average error:** `naive = 12.71%` vs. `damped_holt = 12.98%` (only **`0.26` percentage points** ahead—a very small win), `linear_trend = 15.24%`, and `drift = 18.14%` (`forecast_rolling_backtest.csv`).
  - **Baseline 6-month forecast (`2018-09`–`2019-02`):** Repeats `2018-08` revenue (`848,860.10 BRL/month`) = **`5,093,160.60 BRL` (`5.09M BRL`)** total (`forecast_monthly.csv`).
  - **Simulated Slider Example (`SCN-VAL-02`):** Setting `+2.0` points repeat lift, `-2.0` points late drop, and `0.20` (`20%`) save rate yields **`+98,693.18 BRL` (`~98.69K`)** extra and **`5,191,853.78 BRL` (`~5.19M`)** total (**Simulated** using **Assumed** `94,990` buyers, `6/20` time share, `137.42 BRL` average order, and `20%` save rate).
- **What a business could do:** Treat `5.09M BRL` as a flat historical baseline and test any retention or logistics change in a controlled pilot before budgeting extra revenue.
- **What the data does not prove:** That cutting late orders creates repeat sales or that any Page 7 slider combination reflects real future impact.

---

## Limits (Summary)

1. **No profit data:** Zero cost, fee, or ad-spend fields—all money amounts are revenue (`BRL`).
2. **Old 2016–2018 Brazil-only data:** Does not represent other regions or current e-commerce conditions.
3. **Linked does not mean caused:** Late delivery vs. low star scores, installment count vs. basket size, and past high spend vs. repeat potential do not prove cause and effect ([RISKS_AND_LIMITATIONS.md](RISKS_AND_LIMITATIONS.md)).
4. **Scenarios are assumptions:** Page 7 slider values, `6/20` time share, and save rates are **Simulated** assumptions.
5. **Forecast repeats the last month:** Only `19` full months exist, so seasonality cannot be modeled; the baseline simply repeats `2018-08` (`848,860.10 BRL/month`).
