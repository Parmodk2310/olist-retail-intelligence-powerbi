# Power BI Semantic Model Specification

> Source database: PostgreSQL `olist_retail`, schema `dwh` (Power Query parameters `PgServer`, `PgDatabase`).
> Import Mode; Auto Date/Time **disabled** in Power BI Desktop options.

## 1. Tables & Grains
| Model Table | PostgreSQL Source | Grain | Key / Role |
|---|---|---|---|
| `Dim Date` | `dwh.dim_date` | 1 row per calendar day (continuous, 800 rows) | PK `date_key`; **Mark as Date Table** (`date`); sort `month_name` by `month` |
| `Dim Geography` | `dwh.dim_geography` | 1 row per `zip_code_prefix` (19,177 rows) | PK `geography_key`; set data categories (`zip_code_prefix` -> Postal Code, `city` -> City, `state` -> State or Province, `latitude` -> Latitude, `longitude` -> Longitude) |
| `Dim Customer` | `dwh.dim_customer` | 1 row per `customer_unique_id` (96,096 rows, D-03) | PK `customer_key` |
| `Dim Product` | `dwh.dim_product` | 1 row per `product_id` (32,951 rows) | PK `product_key`; `category_english` includes explicit `'uncategorized'` |
| `Dim Seller` | `dwh.dim_seller` | 1 row per `seller_id` (3,095 rows) | PK `seller_key` |
| `Fact Order Items` | `dwh.fact_order_items` | 1 row per `(order_id, order_item_id)` (112,650 rows) | Core revenue & order-count fact |
| `Fact Orders` | `dwh.fact_orders` | 1 row per `order_id` (99,441 rows) | Delivery, lateness (`is_late_known` NOT NULL + nullable `is_late`, D-13/D-16), order-level payment recon |
| `Fact Payments` | `dwh.fact_payments` | 1 row per `(order_id, payment_sequential)` (103,886 rows) | Payment-mix & installment analysis only (D-05) |
| `Fact Reviews` | `dwh.fact_reviews` | 1 row per `review_id` (99,224 rows; `is_latest_order_review = TRUE` gives 98,673 latest reviews per order, D-06) | Review score analysis (`purchase_date_key`, `is_delivered`, `is_late_known`, `is_late` denormalised from `Fact Orders`); no comment free text |
| `Customer RFM` | `dwh.customer_rfm` | 1 row per valid `customer_unique_id` (94,990 rows) | Pre-computed in Python M6 (Page 3) |
| `Forecast Monthly` | `dwh.forecast_monthly` | 1 row per `(year_month, model_name, series_type)` (100 rows) | Pre-computed non-seasonal D-09 forecast (Page 7) |
| `State Map` | `dwh.v_state_map` | 1 row per customer `state_code` (27 rows) | PK `state_code`; set data categories (`state_code`/`state_name` -> State or Province, `centroid_lat` -> Latitude, `centroid_lon` -> Longitude, Summarize by = None) for Brazil bubble map (D-18) |
| `_Measures` | Calculated blank table | Measure container | Organised into 6 display folders from `dax/measures.dax` |
| `Param Repeat Lift pp` | Numeric Range (`GENERATESERIES`) | 11 rows (`0..5`, step `0.5`) | Disconnected Page 7 What-If parameter; column `Param Repeat Lift pp`, measure `[Param Repeat Lift pp Value]` (**Simulated**) |
| `Param Late Reduction pp` | Numeric Range (`GENERATESERIES`) | 11 rows (`0..5`, step `0.5`) | Disconnected Page 7 What-If parameter; column `Param Late Reduction pp`, measure `[Param Late Reduction pp Value]` (**Simulated**) |
| `Param Late Save Rate` | Numeric Range (`GENERATESERIES`) | 21 rows (`0..1`, step `0.05`) | Disconnected Page 7 What-If parameter (default `0.20`); column `Param Late Save Rate`, measure `[Param Late Save Rate Value]` (**Assumption, not a measured value**) |

## 2. Relationships (All Many-to-One, Single Cross-Filter Direction)
No bidirectional filters. No fact-to-fact relationships.

| From (Many) | To (One) | Status | Notes |
|---|---|---|---|
| `Fact Order Items[purchase_date_key]` | `Dim Date[date_key]` | Active | Purchase date axis (D-04) |
| `Fact Order Items[customer_key]` | `Dim Customer[customer_key]` | Active | |
| `Fact Order Items[product_key]` | `Dim Product[product_key]` | Active | |
| `Fact Order Items[seller_key]` | `Dim Seller[seller_key]` | Active | |
| `Fact Order Items[customer_geography_key]` | `Dim Geography[geography_key]` | Active | Default geography = customer demand |
| `Fact Order Items[seller_geography_key]` | `Dim Geography[geography_key]` | **Inactive** | Activated via `USERELATIONSHIP` in `[Seller Geography Revenue]` |
| `Fact Orders[purchase_date_key]` | `Dim Date[date_key]` | Active | |
| `Fact Orders[customer_key]` | `Dim Customer[customer_key]` | Active | |
| `Fact Orders[customer_geography_key]` | `Dim Geography[geography_key]` | Active | |
| `Fact Payments[purchase_date_key]` | `Dim Date[date_key]` | Active | |
| `Fact Payments[customer_key]` | `Dim Customer[customer_key]` | Active | |
| `Fact Reviews[purchase_date_key]` | `Dim Date[date_key]` | Active | Purchase-date basis for all review KPIs (aligns with `Fact Orders`) |
| `Fact Reviews[creation_date_key]` | `Dim Date[date_key]` | Inactive | Use `USERELATIONSHIP` when analysing review creation date |
| `Fact Reviews[customer_key]` | `Dim Customer[customer_key]` | Active | |
| `Customer RFM[customer_unique_id]` | `Dim Customer[customer_unique_id]` | Active (1:1 single from Dim Customer -> Customer RFM) | Allows state slicing on P3 |
| `Dim Customer[customer_state]` | `State Map[state_code]` | Active | Many-to-one, single direction (`State Map` filters `Dim Customer`; no fact-to-fact joins, D-11/D-18) |

## 3. Model Hygiene & Accessibility Rules
- **Hide technical keys:** Hide all `*_key` columns in every fact and dimension, plus `customer_unique_id` in `Dim Customer` (keep `Summarize by = None` on all numeric IDs/scores such as `order_item_id`, `payment_sequential`, `review_score`).
- **Visual-level filter on trend visuals:** `Dim Date[is_analysis_window] = TRUE` (`2017-01..2018-08`, D-08), while KPI cards show full-dataset totals (`D-17`).
- **Delivery Status helper column:** `'Fact Reviews'[Delivery Status]` (`"On-time"` / `"Late"`, blank when `is_late_known = FALSE`) supports clean category labels on the Delivery star chart.
- **Theme:** Apply `powerbi/theme/olist_theme.json` (`Segoe UI`, >=4.5:1 text contrast, colour-blind-safe Okabe-Ito palette).
- **Important modelling caveat:** `Dim Product` and `Dim Seller` filter `Fact Order Items` only (not `Fact Orders` or `Fact Reviews`); hence `[Total Orders]` is calculated from `Fact Order Items` (D-14).
- **Canonical Customer State (D-19):** All buyer/customer state slicers, visuals, and `state_SP` KPIs use **`Dim Customer[customer_state]`** (via `'State Map'[state_code]`), never `'Dim Geography'[state]` via `customer_geography_key`. `'State Map'[state_code]` filters `Fact Order Items`, `Fact Orders`, `Fact Payments`, `Fact Reviews`, and `Customer RFM` uniformly through `Dim Customer`. Seller-origin metrics use `Fact Order Items[seller_geography_key] -> Dim Geography[geography_key]` and are labelled explicitly as seller geography.
