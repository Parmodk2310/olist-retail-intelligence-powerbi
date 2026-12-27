# Architecture

## 1. Flow
```
Kaggle CSVs ──> data/raw (read-only, checksummed)
                   │  src/ingestion
                   ▼
              data/interim (typed, parsed)
                   │  src/cleaning + src/validation (pandera)
                   ▼
             data/processed (parquet/CSV, reproducible)
                   │  src/ingestion/load_postgres.py
                   ▼
        PostgreSQL  schema stg  (1:1 with processed files)
                   │  sql/staging -> sql/dimensions -> sql/facts
                   ▼
        PostgreSQL  schema dwh  (star schema)
                   │  sql/views, sql/kpis, sql/tests
                   ├──> src/analytics (RFM, cohorts, delivery, forecast, scenarios)
                   └──> Power BI Desktop (Power Query -> model -> DAX -> 7 pages)
```
Include a rendered diagram (Mermaid in README) at the end of the build, generated from this.

## 2. Layers
| Layer | Purpose | Rule |
|-------|---------|------|
| raw | Original files | Never modified; SHA-256 manifest |
| interim | Typed/parsed copy | Only mechanical changes |
| processed | Cleaned, validated | Every rule logged with affected rows |
| stg (Postgres) | Landing | No business logic |
| dwh (Postgres) | Star schema | PK/FK enforced, grain documented |
| views/kpis | Semantic layer | Source of truth for KPIs |

## 3. Dimensions
| Table | Grain | Key |
|-------|-------|-----|
| dim_customer | one row per `customer_unique_id` | customer_key (surrogate) |
| dim_product | one row per `product_id` (+ English category) | product_key |
| dim_seller | one row per `seller_id` | seller_key |
| dim_geography | one row per zip-code prefix | geography_key |
| dim_date | one row per calendar day (cover full order range) | date_key (YYYYMMDD int) |

`dim_product` handles the two categories missing from the translation table with an explicit
`'uncategorized'` / untranslated-flag rule, not a silent null.

## 4. Facts
| Table | Grain (one row per ...) | Measures | Keys |
|-------|-------------------------|----------|------|
| fact_order_items | order item (`order_id` + `order_item_id`) | price, freight_value, is_revenue_order | order_id (degenerate), customer_key, product_key, seller_key, purchase_date_key, customer_geography_key, seller_geography_key |
| fact_orders | order | status, purchase/approved/carrier/delivered/estimated timestamps, delivery_days, delay_days, is_delivered, is_late, item_count, order_price_total, order_freight_total, payment_total | customer_key, purchase_date_key, customer_geography_key |
| fact_payments | payment row (`order_id` + `payment_sequential`) | payment_type, installments, payment_value | order_id, customer_key, purchase_date_key |
| fact_reviews | review row (`review_id` + `order_id`) | review_score, has_comment, response_hours | order_id, customer_key, creation_date_key |

Views: `v_order_reviews_latest` (one row per order, rule D-06), `v_order_payments_agg` (one row per order, rule D-05).

## 5. Fan-out controls
- Payments and reviews are collapsed to order grain in CTEs before joining to items.
- Every load/transform script ends with a row-count assertion against the expected grain.
- SQL tests assert uniqueness on each fact's grain columns.
- Reconciliation test: sum of item price+freight per order versus payment total, with the gap reported (not hidden).

## 6. Power BI model
Star schema, single-direction relationships, dimension -> fact (one-to-many):
```
Dim Date ─────┬─> Fact Order Items
Dim Customer ─┼─> Fact Order Items, Fact Orders, Fact Payments
Dim Product ──┴─> Fact Order Items
Dim Seller ───> Fact Order Items
Dim Geography ─> Fact Order Items (customer geo, active), Fact Order Items (seller geo, inactive; USERELATIONSHIP)
Dim Date ─────> Fact Orders, Fact Payments, Fact Reviews
```
`Dim Date` is marked as the date table. Technical keys hidden. Measures live in a dedicated `_Measures` table with display folders.
Details in `POWERBI_BUILD_GUIDE.md`.

## 7. Code layout (adapted from the brief, with justification)
- Keep: `src/{ingestion,cleaning,transformation,validation,analytics}`, `sql/*`, `tests/{unit,integration,data_quality}`, `powerbi/{dax,power_query,screenshots}`.
- Add: `src/config.py`, `src/logging_setup.py`, `src/pipeline.py` (single CLI entry: `python -m src.pipeline run --stage all`).
- Add `docs/figures/` for generated charts.
- Merge the duplicate doc names in the brief (UPPERCASE planning docs vs lowercase delivery docs): planning docs stay UPPERCASE; `data_quality_report.md` and `business_insights.md` are generated/final outputs.
- Not created until they have real content: notebooks (only after the underlying `src` code exists; notebooks must import from `src`, not duplicate logic).

## 8. Environment variables
`PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD, DATA_DIR, KAGGLE_USERNAME, KAGGLE_KEY` (optional). Provided via `.env` (ignored) and documented in `.env.example` with dummy values.

## 9. Reproducibility
Pinned dependencies, deterministic seeds, raw checksums in the manifest, one-command pipeline, CI runs unit tests plus data-quality tests on a tiny committed fixture (not the full dataset).
