# Power Query M Import Guide (Paste-Ready)

> Note: Power Query scripts are text artifacts; Power BI Desktop steps below are performed by a human on Windows.

## Step (a) — Create Parameters (`PgServer` and `PgDatabase`)
Choose **either** method:

### Option 1: Manage Parameters UI (Recommended)
1. Open **Power BI Desktop** -> **Home** -> **Transform data** (opens Power Query Editor).
2. Click **Manage Parameters** -> **New Parameter**:
   - Name: `PgServer` | Required: checked | Type: `Text` | Suggested Values: `Any value` | Current Value: `localhost`
3. Click **New** to add a second parameter:
   - Name: `PgDatabase` | Required: checked | Type: `Text` | Suggested Values: `Any value` | Current Value: `olist_retail`
4. Click **OK**.

### Option 2: Paste the Two Parameter `.pq` Files
1. In Power Query Editor: **Home** -> **New Source** -> **Blank Query** -> **Advanced Editor**.
2. Replace all text in Advanced Editor with the contents of `00_PgServer.pq`, click **Done**, and rename the query in the **Properties** pane on the right to **`PgServer`**.
3. Repeat with `00_PgDatabase.pq` and rename the query to **`PgDatabase`**.

---

## Step (b) — Paste Each Table Query in Order
Create each table via **Home** -> **New Source** -> **Blank Query** -> **Advanced Editor**, paste the full file contents, click **Done**, and rename the query to the **Exact Query Name** below (must match `powerbi/MODEL_SPEC.md` and `powerbi/dax/measures.dax`):

| Order | File | Exact Query Name | PostgreSQL Source (`dwh`) |
|---:|---|---|---|
| 1 | `dim_date.pq` | `Dim Date` | `dwh.dim_date` |
| 2 | `dim_geography.pq` | `Dim Geography` | `dwh.dim_geography` |
| 3 | `dim_customer.pq` | `Dim Customer` | `dwh.dim_customer` |
| 4 | `dim_product.pq` | `Dim Product` | `dwh.dim_product` |
| 5 | `dim_seller.pq` | `Dim Seller` | `dwh.dim_seller` |
| 6 | `fact_order_items.pq` | `Fact Order Items` | `dwh.fact_order_items` |
| 7 | `fact_orders.pq` | `Fact Orders` | `dwh.fact_orders` |
| 8 | `fact_payments.pq` | `Fact Payments` | `dwh.fact_payments` |
| 9 | `fact_reviews.pq` | `Fact Reviews` | `dwh.fact_reviews` |
| 10 | `customer_rfm.pq` | `Customer RFM` | `dwh.customer_rfm` |
| 11 | `forecast_monthly.pq` | `Forecast Monthly` | `dwh.forecast_monthly` |
| 12 | `state_map.pq` | `State Map` | `dwh.v_state_map` |

> `Fact Reviews` reads `dwh.fact_reviews` (no free-text comments) with `purchase_date_key`, `is_delivered`, `is_late`, and `is_latest_order_review` so DAX measures (`[Average Review Score]`, `[On-Time Review Score]`, `[Late Delivery Review Score]`) filter `Fact Reviews` directly without fact-to-fact relationships (D-11), and slice by `Dim Date` via the active `purchase_date_key` relationship (D-04).
> `State Map` reads `dwh.v_state_map` (27 rows, one per Brazilian state) with clean coordinates averaged strictly within Brazil's bounding box (`D-18`), preventing world-map zoom failures. Set data categories in Model view: `state_code`/`state_name` -> **State or Province**, `centroid_lat` -> **Latitude**, `centroid_lon` -> **Longitude** (`Summarize by = None`).

---

## Step (c) — Set PostgreSQL Credentials
1. When prompted for credentials (or via **File** -> **Options and settings** -> **Data source settings** -> **Edit Permissions**):
2. Select the **Database** tab on the left (do **not** use Windows auth).
3. Enter User name: **`olist_app`** and the local password from your `.env` file.
4. Click **Connect** / **Save**.

---

## Step (d) — Close & Apply
1. Before closing Power Query Editor, confirm no query shows warning icons or `Error` cells.
2. Click **Home** -> **Close & Apply** to load all 12 tables into the model in Import Mode.
3. Configure relationships, hidden keys, `Dim Date` date table marking, and `_Measures` per `powerbi/MODEL_SPEC.md` and `powerbi/dax/measures.dax`.

---

## Step (e) — First Reconciliation Check
1. Create `[Total Revenue]` in `_Measures`:
   ```DAX
   Total Revenue = CALCULATE ( SUM ( 'Fact Order Items'[price] ), 'Fact Order Items'[is_revenue_order] = TRUE () )
   ```
2. Place `[Total Revenue]` in a **Card** visual with no slicers active.
3. Confirm it equals **`13,494,400.74`** (matching `KPI-01` (`all`) in `powerbi/expected_kpis.csv`).
4. Proceed through `powerbi/VALIDATION_CHECKLIST.md` for all 4 filter contexts.

---

## Troubleshooting

- **`Expression.Error: The name 'PgServer' wasn't recognized` (or `'PgDatabase'`)**
  - Cause: The parameters were not created yet, or were named differently (e.g., `Query1`), or a single record query was pasted instead of two separate scalar parameters.
  - Fix: Delete any `Query1` record and create two separate parameters named exactly `PgServer` and `PgDatabase` (Step a), then click **Refresh Preview**.

- **Credentials prompt keeps reappearing or fails login**
  - Cause: Wrong authentication tab selected (`Windows` instead of `Database`) or wrong database user.
  - Fix: Open **Data source settings** -> **Edit Permissions** -> **Edit Credentials** -> select **Database** tab -> enter `olist_app` and your `.env` `PGPASSWORD`.

- **Encryption / SSL warning (`We couldn't authenticate with the credentials provided` or `Encryption support` prompt)**
  - Cause: Local PostgreSQL on `localhost` typically does not enable SSL by default, while Power BI Desktop defaults to encrypted connections.
  - Fix: In **Data source settings** -> **Edit Permissions** -> uncheck **Encrypt connections**, click **OK**, and click **Refresh Preview**.

- **A table shows `Error` cells or column/type conversion errors**
  - Cause: Upstream schema drift, missing `dwh` view/table, or uncommitted M4/M6 load.
  - Fix: Click the white space next to `Error` in a cell to read the exact message. Confirm PostgreSQL `olist_retail` has all `dwh` tables/views loaded (`python -m src.pipeline run --stage all` or inspect `dwh.*` in `psql`), and verify column names in the `.pq` script match `dwh` (`Fact Reviews` requires M4 `sql/views/02_v_order_reviews_latest.sql` and `Customer RFM` / `Forecast Monthly` require M6 `--stage analytics`).
