# Olist Retail Intelligence & Revenue Analytics

End-to-end retail analytics project built on the public **Olist Brazilian E-Commerce dataset** (September 2016–October 2018, currency: Brazilian Reais / BRL). It turns 9 raw CSV files into cleaned tables, a PostgreSQL reporting database, verified SQL and Python checks, and a 7-page Power BI report.

> **Important limit:** Every money number measures **revenue** (item price, or item price plus customer shipping). The dataset has **no product cost, shipping cost, or marketplace fee data**, so **profit is never measured**.

---

## 1. The Problem

Raw exports from an online marketplace store orders, items, payments, reviews, and zip codes in separate tables. Counting directly across those raw tables creates silent mistakes: multiple payments per order double-count sales, per-order customer IDs hide repeat buyers, and duplicate zip codes inflate row counts. This project builds one checked source of truth to answer:
- How did monthly sales change, and which states and product types drive revenue?
- Do first-time shoppers come back to buy again?
- How often do orders arrive late, and how do star ratings compare between on-time and late deliveries?
- Can simple methods forecast the next 6 months of sales, and what happens under user-controlled "what-if" assumptions?

---

## 2. Data & Tools

- **Data:** Public [Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (`CC BY-NC-SA 4.0`), `9` CSV files (`1,550,922` raw rows recorded in [docs/data_quality_report.md](docs/data_quality_report.md); file sizes and SHA-256 checksums in [data/raw/MANIFEST.md](data/raw/MANIFEST.md)), covering September 2016 to October 2018. Raw files are kept read-only and checksummed.
- **Tools:**
  - **Data cleaning & checks:** Python 3.11 (`pandas`, `numpy`, automated rule checks, settings from `.env`)
  - **Database & SQL:** PostgreSQL 15+ (landing tables + clean reporting tables), `SQLAlchemy`, `psycopg2-binary`
  - **Forecasting & charts:** `scikit-learn`, `statsmodels`, `matplotlib`, `seaborn`
  - **Report:** Power BI Desktop ([powerbi/project/Olist_Retail_Intelligence.pbip](powerbi/project/Olist_Retail_Intelligence.pbip)), Power Query M, DAX measures
  - **Testing & code quality:** `pytest` (unit, data rule, SQL-vs-Python, and PostgreSQL integration tests), `ruff`, `mypy`, GitHub Actions

---

## 3. How Data Flows

```mermaid
flowchart LR
    A["Raw Kaggle CSVs (9 files, read-only)"] --> B["Python Check & Load (src/ingestion)"]
    B --> C["Clean & Validate Rules (src/cleaning)"]
    C --> D["PostgreSQL Landing Tables (stg)"]
    D --> E["PostgreSQL Reporting Tables (dwh)"]
    E --> F["SQL Metric Truth & Tests (sql/kpis, sql/tests)"]
    E --> G["Python Analysis & Past Forecast Tests (src/analytics)"]
    E --> H["Power BI Desktop 7-Page Report"]
```

---

## 4. What Each of the 7 Power BI Pages Answers

| # | Page | Question It Answers |
|---|---|---|
| 1 | **Home** | What are the overall headline numbers (revenue, orders, customers, average order, late rate, average review), how did monthly sales grow, and which states bring in the most revenue? |
| 2 | **Sales** | How does item revenue compare with total order value including shipping and delivered sales, how did monthly, year-to-date, month-over-month, and year-over-year sales move, which payment methods customers use, and why does the payment reconciliation gap occur? |
| 3 | **Products** | Which product categories bring in the most revenue, how concentrated are sales across top individual items, and which customer states, cities, and seller regions generate the most revenue? |
| 4 | **Customers** | How many shoppers buy more than once, and how do buyers split by how recently they bought and how much they spent? |
| 5 | **Cohorts** | Out of each month's first-time buyers (`2017-01`–`2018-07`), what share came back to buy again 1 to 12 months later? |
| 6 | **Delivery** | How fast do orders arrive vs. the promised date, which states have the highest late rates, and how do star ratings compare between on-time and late deliveries? |
| 7 | **Forecast** | How did simple forecast methods score on a 3-month past test, what is the 6-month baseline forecast, and what changes under **Simulated** slider assumptions? |

### Report Screenshots

**1. Home**
![Home dashboard page](powerbi/screenshots/P1_home.png)

**2. Sales**
![Sales dashboard page](powerbi/screenshots/P2_sales.png)

**3. Products**
![Products dashboard page](powerbi/screenshots/P3_products.png)

**4. Customers**
![Customers dashboard page](powerbi/screenshots/P4_customers.png)

**5. Cohorts**
![Cohorts dashboard page](powerbi/screenshots/P5_cohorts.png)

**6. Delivery**
![Delivery dashboard page](powerbi/screenshots/P6_delivery.png)

**7. Forecast (Simulated)**
![Forecast dashboard page](powerbi/screenshots/P7_forecast.png)

---

## 5. Five Main Findings

Every number below comes from verified PostgreSQL, Python, and Power BI outputs (`sql/kpis/results/`, `powerbi/expected_kpis.csv`, and `data/processed/` after running Step 4). Statements are tagged as **Observed** (directly in the data), **Derived** (computed metric or test), **Assumption**, or **Simulated** (what-if slider math).

1. **Almost every buyer purchases only once (`3.04%` repeat rate; `0.45%` next-month return) — *Derived***
   - **Number:** Out of `94,990` valid customers, `92,102` (`96.96%`) placed 1 order and only `2,888` (`3.04%`) placed 2 or more orders. Across all `94,990` buyers, `0.45%` (`0.4516%`) bought again the next month (`0.48%` across the `2017-01`–`2018-07` groups shown on the Cohorts page; best `100+` buyer group is `2017-10` at `0.71%`). Higher-spending one-time groups (`14,720` recent high-spend + `14,009` older high-spend) represent `58.09%` of revenue.
   - **What a business could do:** Test simple follow-up messages for recent high-spend first-time shoppers rather than discounting every buyer.
   - **What the data does not prove:** That high past spend proves those shoppers would return if messaged, or that follow-up campaigns work here (no campaign or promotion records exist).

2. **Late deliveries (`6.77%`) go together with much lower star ratings (`2.27` vs. `4.29` stars) — *Observed***
   - **Number:** Across `96,470` delivered orders with a known delivery date, `6,534` (`6.77%`) arrived after the promised day (`11.88` days early on average). Late orders averaged `2.27` stars (`53.77%` 1-star, `16.53%` 5-star across `6,381` reviewed orders) vs. `4.29` stars on time (`6.62%` 1-star, `62.27%` 5-star across `89,443` orders). Among states with at least `300` delivered orders, late rates ran from `4.04%` (`PR`) and `4.49%` (`SP`) up to `17.36%` (`MA`) and `21.41%` (`AL`).
   - **What a business could do:** Review shipping partners, dispatch deadlines, and delivery promises on routes into high-late states (`RJ` `12.11%`, `MA`, `AL`).
   - **What the data does not prove:** That late delivery *causes* low star ratings (for example, stockouts can cause both delays and bad reviews) or that higher ratings lead to repeat purchases.

3. **Sales lean heavily on São Paulo (`38.28%`) and credit cards (`78.47%`), while product demand is spread thin — *Observed / Derived***
   - **Number:** Total Revenue is `13,494,400.74 BRL` (`15,735,527.03 BRL` including customer shipping; `98,199` valid orders with items; `137.42 BRL` average order). Buyers in São Paulo (`SP`) account for `5,165,781.70 BRL` (`38.28%` of revenue) and `41,130` orders (`41.88%`). Credit cards carry `78.47%` (`12,350,042.56 BRL`) of valid payments (`boleto` `17.96%`), and `10`-installment orders average larger baskets (`416.44 BRL` vs. `120.56 BRL` for `1` payment). Across `72` category groups, the top `10` products make up only `3.34%` of revenue (`health_beauty` leads at `9.31%`).
   - **What a business could do:** Keep credit-card installment checkout reliable while spreading warehouse coverage beyond `SP`.
   - **What the data does not prove:** That offering installments causes larger baskets (buyers may pick installments because an item already costs more) or which states/categories make the highest profit (costs and fees are missing).

4. **Big early-2018 percentage jumps mostly came from a very small early-2017 base — *Derived***
   - **Number:** Active sales span `2017-01` to `2018-08` (`99.70%` of valid orders). Revenue grew from `120,098.27 BRL` (`2017-01`) to a peak in `2017-11` (`1,003,862.14 BRL`), then leveled around `848,860.10 BRL` in `2018-08`. That small `2017-01` base inflates `2018-01` year-over-year growth (`+687.2%`), while `2018-08` slowed to `+49.38%` (`-3.32%` vs. prior month).
   - **What a business could do:** Track monthly sales totals and 3-month sums (`2,590,169.90 BRL` ending `2018-08`) alongside percentages when setting goals.
   - **What the data does not prove:** Why growth leveled off in mid-2018 (marketing spend and competition are not in the data).

5. **Repeating the last month beat every trend forecast on past tests; slider scenarios are purely *Simulated* — *Derived / Simulated***
   - **Number:** On `19` full months (`2017-02`–`2018-08`), repeating last month (`naive`) had `15.00%` average error on the 3-month test (`2018-06`–`2018-08`), beating `drift` (`26.55%`), `damped_holt` (`28.68%`), and `linear_trend` (`35.12%`). Across a 7-round rolling test, repeating last month (`12.71%` error) beat damped trend (`12.98%`) by just `0.26` percentage points—a very small margin. Repeating `2018-08` (`848,860.10 BRL/mo`) gives a `6`-month baseline of `5,093,160.60 BRL` (`5.09M`). On Page 7, `+2` points repeat lift, `-2` points late drop, and `0.2` (`20%`) save rate yields `+98,693.18 BRL` (`~98.69K`) extra and `5,191,853.78 BRL` (`~5.19M`) total (**Simulated**).
   - **What a business could do:** Use the flat `5.09M BRL` baseline as a cautious reference and run real small trials before expecting extra sales from retention or delivery changes.
   - **What the data does not prove:** That fewer late orders cause repeat buying, or that the `20%` save rate or `+98.69K BRL` extra would occur in real life.

See [docs/business_insights.md](docs/business_insights.md) for full details and exact file links.

---

## 6. Limits

1. **No profit data:** Only item price and customer shipping (`BRL`) exist—never product cost, carrier cost, or marketplace fees.
2. **Old 2016–2018 Brazilian data:** Results apply to one marketplace in Brazil (`2016–2018`), not other regions or current e-commerce.
3. **Linked does not mean caused:** Late delivery vs. low star scores, installment size vs. basket size, and high past spend vs. repeat potential are observational only.
4. **Scenarios are invented assumptions:** Page 7 slider lifts, save rates, and the `6/20` time share are **Simulated** assumptions, not measured impact.
5. **Forecast repeats the last month:** With only `19` full months, seasonal cycles cannot be learned; the baseline simply repeats `2018-08` (`848,860.10 BRL/month`) for 6 months (`5.09M BRL` total).

---

## 7. Quick Start (From Zero to Running)

### Prerequisites
- **Python 3.11+**, **Git**, **PostgreSQL 15+**, and **Power BI Desktop** (Windows, to open the report).

### Step 1: Clone & Create Python Virtual Environment
```powershell
git clone https://github.com/Parmodk2310/olist-retail-intelligence-powerbi.git
cd olist-retail-intelligence-powerbi
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

### Step 2: Download the Dataset
1. Open **https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce** (`CC BY-NC-SA 4.0`).
2. Download and unzip all **9 CSV files** directly into `data/raw/` (never edit or commit them):
   - `olist_orders_dataset.csv`
   - `olist_customers_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_order_payments_dataset.csv`
   - `olist_order_reviews_dataset.csv`
   - `olist_products_dataset.csv`
   - `olist_sellers_dataset.csv`
   - `olist_geolocation_dataset.csv`
   - `product_category_name_translation.csv`
   *(Optional Kaggle CLI alternative with `KAGGLE_USERNAME`/`KAGGLE_KEY` env vars: `kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip`.)*

### Step 3: Set Up PostgreSQL From Zero
1. Connect to PostgreSQL as the superuser (`postgres`) via `psql` or pgAdmin and run:
   ```sql
   CREATE ROLE olist_app WITH LOGIN PASSWORD 'replace_with_local_password';
   CREATE DATABASE olist_retail OWNER olist_app;
   CREATE DATABASE olist_test OWNER olist_app;
   ```
   *(Because `olist_app` owns both databases, PostgreSQL 15+ lets the pipeline create the `stg` and `dwh` schemas automatically without superuser access.)*
2. Copy `.env.example` to `.env` and fill in the matching settings:
   ```dotenv
   PGHOST=localhost
   PGPORT=5432
   PGDATABASE=olist_retail
   PGUSER=olist_app
   PGPASSWORD=replace_with_local_password
   DATA_DIR=data
   LOG_LEVEL=INFO
   ```
   *(Never commit `.env`—it is ignored by `.gitignore`. `tests/integration/test_postgres_fixture.py` automatically overrides `PGDATABASE` to `olist_test`.)*

### Step 4: Run the Full Pipeline
```powershell
python -m src.pipeline run --stage all
```
Runs `ingest` → `clean` → `warehouse` → `sql` → `analytics`.

### Step 5: Run Verification & Tests
```powershell
ruff check .
ruff format --check .
mypy src
pytest -m "not postgres" -v
pytest -m postgres -v
python -m src.validation.compare_powerbi_kpis
python -m src.validation.compare_powerbi_scenarios
```
*(Before Step 4 generates `data/processed/`, run the CI-equivalent command: `pytest -m "not requires_full_data and not postgres" -v`.)*

### Step 6: Open Power BI Desktop & Enable Map Security
1. Open Power BI Desktop → **File → Options and settings → Options → Global → Security** → tick **Use Map and Filled Map visuals** → click **OK** (required once on each machine so the Brazil map on **Home** renders).
2. Open [powerbi/project/Olist_Retail_Intelligence.pbip](powerbi/project/Olist_Retail_Intelligence.pbip).
3. Under **Transform data → Edit parameters**, verify `PgServer` (`localhost`) and `PgDatabase` (`olist_retail`), then click **Refresh**.

---

## 8. Reconciliation & Test Results (Observed)

| Check | Result | Scope / Source |
|---|---|---|
| SQL vs. Python KPIs & 220-row Cohort Matrix | **Requires `data/processed/`** | `tests/integration/test_kpi_consistency.py` (skipped in CI; run after Step 4) |
| Power BI DAX vs. SQL (`compare_powerbi_kpis`) | **92 / 92 passed** | `23` measures × `4` contexts (`powerbi/expected_kpis.csv`) |
| Power BI DAX vs. Expected Scenarios (`compare_powerbi_scenarios`) | **12 / 12 passed** | `2` scenario measures × `6` cases (`powerbi/expected_scenarios.csv`) |
| Unit, Data Rule & Non-Postgres Integration | **35 passed** | Clean copy / CI (`-m "not requires_full_data and not postgres"`; 3 `requires_full_data` tests need `data/processed/` from Step 4) |
| PostgreSQL Fixture Integration (`olist_test`) | **1 passed** | `pytest -m postgres -v` |
| Lint & Types | **Passed** | `ruff check .`, `ruff format --check .`, `mypy src` |

*(Headline SQL KPIs: Total Revenue `13,494,400.74 BRL`, GMV `15,735,527.03 BRL`, Delivered Revenue `13,221,498.11 BRL`, Total Orders `98,199`, AOV `137.42 BRL`, Unique Customers `94,983` item-valid / `94,990` RFM, Repeat Rate `3.04%`, Avg Delivery `12.56` days, Late Rate `6.77%`, Avg Review `4.09`.)*

---

## 9. Repository Layout

- `src/` — Loading, cleaning, data rule checks, PostgreSQL loader, SQL/Python analysis, and comparison scripts
- `sql/` — Idempotent PostgreSQL table definitions, reporting loads, KPI queries, and zero-failure SQL tests
- `powerbi/` — Power BI PBIP semantic model + 7-page report (`project/`), M queries, DAX measures, themes, and check CSVs
- `tests/` — Small test fixture plus unit, data-quality, and PostgreSQL integration tests
- `docs/` — Architecture, KPI definitions, decisions (`D-01`–`D-19`), data dictionary, risks, and [business_insights.md](docs/business_insights.md)

---

## 10. Licence & Attribution

- **Code:** [MIT License](LICENSE)
- **Dataset:** [Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) under **CC BY-NC-SA 4.0**.
