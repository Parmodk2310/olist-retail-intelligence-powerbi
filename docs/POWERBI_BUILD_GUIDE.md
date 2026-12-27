# Power BI Build Guide (Desktop Assembly)

Automated scripts cannot create or validate a PBIX binary. This repository provides Power Query scripts (`powerbi/power_query/*.pq`),
`DAX_LIBRARY.md`, this spec, `powerbi/project/` (PBIP), and `powerbi/expected_kpis.csv` for opening and verifying in Power BI Desktop (Windows).

## 1. Connect
Get Data -> PostgreSQL database. Import mode (about 100k orders fits easily). Read only from `dwh` views/tables.
Credentials are entered in Power BI's UI; never stored in the repo. Use parameters `PgServer`, `PgDatabase` in Power Query.

## 2. Tables and keys
| Model table | Source | Notes |
|-------------|--------|-------|
| Dim Date | dwh.dim_date | Mark as date table; sort month name by month number; add `is_analysis_window` |
| Dim Customer | dwh.dim_customer | Hide keys. No names/PII exist |
| Dim Product | dwh.dim_product | `category_english`, hide `product_id` columns not needed, drop dimension columns not used |
| Dim Seller | dwh.dim_seller | |
| Dim Geography | dwh.dim_geography | Set data category for state/city/lat/lng |
| Fact Order Items | dwh.fact_order_items | Hide all `_key` columns; summarise = None |
| Fact Orders | dwh.fact_orders | |
| Fact Payments | dwh.fact_payments | |
| Fact Reviews | dwh.v_order_reviews_latest | One review per order; exclude comment text |
| _Measures | blank | Holds all DAX; display folders as in DAX_LIBRARY |

## 3. Relationships (all many-to-one, single direction, dimension filters fact)
- Dim Date[date_key] -> Fact Order Items[purchase_date_key], Fact Orders[purchase_date_key], Fact Payments[purchase_date_key], Fact Reviews[creation_date_key]
- Dim Customer[customer_key] -> Fact Order Items, Fact Orders, Fact Payments, Fact Reviews
- Dim Product[product_key] -> Fact Order Items
- Dim Seller[seller_key] -> Fact Order Items
- Dim Geography[geography_key] -> Fact Order Items[customer_geography_key] (active); Fact Order Items[seller_geography_key] (inactive)
- Fact Orders[customer_geography_key] -> Dim Geography (active) for order-level geography
No bidirectional filters. No fact-to-fact relationships. Disable auto date/time in options.

## 4. Theme and accessibility
One JSON theme file in `powerbi/`. Font: Segoe UI. Text contrast at least 4.5:1. Colour-blind safe palette.
Never encode meaning by colour only (use labels or patterns). Alt text on every visual. Tab order set.
Mark each trend page with the analysis window and "revenue, not profit".

## 5. Pages
Common to every page: slicers (date range, category, state), navigation bar, footer with data source and window note, dynamic title measures.

### P1 Executive Overview
Cards: Total Revenue, Total Orders, Unique Customers, AOV, YoY Growth (blank-aware). Line: monthly revenue. Bar: top categories. Map or filled map: revenue by state. Text box: three recommendations **written from verified insights only**. Drill-through to P2 and P5.

### P2 Sales Intelligence
Monthly and quarterly revenue (toggle via field parameter), orders by month, category revenue, top products table, MoM line, YTD, rolling 3M. Matrix with date hierarchy.

### P3 Customer Intelligence
RFM segment sizes and revenue (segments pre-computed in Python/SQL and loaded as `dwh` table `customer_rfm`; document that it is not DAX-derived), new vs returning (by month), repeat rate card, cohort heatmap (matrix with conditional formatting), frequency distribution, customer value histogram (binned).

### P4 Product Intelligence
Top products, category contribution (treemap or bar), review score by category, Pareto / concentration curve, comparison scatter (revenue vs avg review).

### P5 Geographic Intelligence
State bar and map, city table (top N), orders per customer by region, delivery days and late rate by state. Use customer geography for demand; seller geography via inactive relationship in a clearly titled visual.

### P6 Delivery & Customer Experience
Avg delivery days, late rate, estimated vs actual (average delay days, distribution), review score distribution, review score by late vs on-time, monthly trend of late rate.

### P7 Forecast & Strategy
Historical vs forecast line with interval (forecast table loaded from `dwh.forecast_monthly`, produced by Python, with model name and backtest error shown on the page). Scenario controls via what-if parameters (clearly labelled **Simulated**). Opportunities and risks text driven by verified findings.

## 6. Interactions
Drill-through pages: Category detail, State detail. Report tooltips: mini trend + share. Bookmarks for navigation. Sync slicers across pages 1-6. Mobile layout optional (document if skipped).

## 7. Performance
Remove unused columns; integer keys; no free text; Performance Analyzer on every page; record load time and model size in the README.

## 8. Validation (blocking)
1. Open `powerbi/expected_kpis.csv`.
2. For each KPI and each of 4 filter contexts (all, one month, one state, one category) compare to the card.
3. Record results in the reconciliation matrix. Fix mismatches before styling.
4. Save screenshots to `powerbi/screenshots/` (one per page, named `P1_executive_overview.png`, etc.).

## 9. PBIX in Git
A `.pbix` is binary and can be large. If under about 25 MB keep it in the repo; otherwise attach to a GitHub Release and link it.
Optionally save as a PBIP project (text-based) so the model diffs in Git: decide and record in DECISIONS.
