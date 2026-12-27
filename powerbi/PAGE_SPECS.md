# Power BI Report Blueprints (7 Pages + 2 Tooltip Pages) — `1280 x 720` Design System

> **Status:** Design & build specification (`UNVERIFIED` in Power BI Desktop; text blueprint specification only).
> **Grid & Navigation Rail:** `1280 x 720 px` (`8-px` spacing grid, `16 px` margins/gutters), fixed **`64 px` Left Navigation Rail** (`x = 16, width = 64`) with vertical `pageNavigator` (`Pages 1–7`) + `"Clear filters"` `actionButton`, and fixed top-right slicer slot (`y = 16, height = 56`). See [`powerbi/DESIGN_SYSTEM.md`](DESIGN_SYSTEM.md) and **DECISIONS D-17, D-18, D-19**.
> **Full-dataset KPI rule (D-17):** Every KPI strip shows full-dataset values matching [`powerbi/expected_kpis.csv`](expected_kpis.csv) (`all`) unless sliced. Time-window limits (`Dim Date[is_analysis_window] = TRUE`, `2017-01..2018-08`; or `2017-02..2018-08` on Page 7) apply strictly via **visual-level filters** on trend charts and are stated in each chart's subtitle.
> **Report Project & Expected Values:** `powerbi/project/Olist_Retail_Intelligence.Report/` | [`powerbi/expected_page_values.csv`](expected_page_values.csv).
> **Default theme:** [`powerbi/theme/olist_light.json`](theme/olist_light.json) (alternatives: `olist_dark.json`, `olist_warm.json`). Fixed semantic colours: On-Time = `#0072B2` (Blue/Teal), Late = `#D55E00` (Warm Red-Orange).

---

## Page 1 — Executive Overview

- **Single Question:** How is Olist performing overall across Brazil, and what drives revenue concentration and customer satisfaction?
- **So-What Subtitle:** Monthly sales plateaued near 0.9M BRL in 2018 while SP drives 5.17M BRL and late deliveries cut reviews by 2.02 stars.
- **Page-Level Filters:** None (`D-17` — full-dataset KPIs).
- **Slicers (`2`):** `Dim Date[year_month]` (`Month`), `State Map[state_code]` (`Customer State`), synced across Pages 1–4 and 6.
- **KPI Strip (`1`):** `Total Revenue` (`13,494,401 BRL`), `Total Orders` (`98,199`), `Unique Customers` (`94,983`), `Average Order Value` (`137 BRL`), `Late Delivery Rate` (`6.77%`), `Average Review Score` (`4.09`).
- **Content Visuals (`4`, Hero = Brazil Bubble Map):** Hero Brazil Bubble Map (`P1-V2`), Monthly Revenue Line Chart (`P1-V3`), On-Time vs Late Review Score (`P1-V4`), Top 10 Categories Bar (`P1-V5`). *(Top 10 States Customer vs Seller bar chart lives on Page 3.)*
- **Insight Callouts (`3` one-sentence callouts):**

### Layout Table (Page 1)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P1-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P1-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P1-H0 | `textbox` | 96 | 16 | 768 | 56 | Executive Overview | Revenue plateaued near 0.9M BRL in 2018 while SP drives 5.17M BRL and late orders cut reviews by 2.02 stars. |
| P1-S1 | `slicer` | 880 | 16 | 184 | 56 | Month | — |
| P1-S2 | `slicer` | 1080 | 16 | 184 | 56 | State | — |
| P1-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Full-Dataset KPI Strip | Full dataset totals (D-17) |
| P1-V2 | `map` | 96 | 184 | 480 | 400 | SP Drives 5.17M BRL While Rio Hits 12.11% Late Delivery | Bubble size = Total Revenue; colour = Late Delivery Rate (`State Map`, D-18) |
| P1-V3 | `lineChart` | 592 | 184 | 672 | 192 | Revenue Peaked at 1.00M BRL in Nov 2017 Then Plateaued Near 0.85M | Total revenue by month (2017-01..2018-08 analysis window) |
| P1-V4 | `clusteredBarChart` | 592 | 392 | 328 | 192 | Late Orders Drop Reviews by 2.02 Stars | On-Time (`4.29`) vs Late (`2.27`) score |
| P1-V5 | `clusteredBarChart` | 936 | 392 | 328 | 192 | Health Beauty Leads at 1.26M BRL | Top 10 categories descending (hover tooltip) |
| P1-C1 | `textbox` | 96 | 600 | 384 | 64 | Geographic Takeaway | — |
| P1-C2 | `textbox` | 496 | 600 | 376 | 64 | Growth & Retention | — |
| P1-C3 | `textbox` | 888 | 600 | 376 | 64 | Delivery Impact | — |
| P1-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce (2016–2018, CC BY-NC-SA 4.0) \| Currency: BRL (revenue, not profit) \| Cards show full dataset (D-17) |

### Fields, Filters, Tooltips & Expected Values (Page 1)
- **P1-V1 (`cardVisual`):** `_Measures[Total Revenue]` (`13,494,401 BRL`), `_Measures[Total Orders]` (`98,199`), `_Measures[Unique Customers]` (`94,983`), `_Measures[Average Order Value]` (`137 BRL`), `_Measures[Late Delivery Rate]` (`6.77%`), `_Measures[Average Review Score]` (`4.09`).
- **P1-V2 (`map` — Hero Brazil Bubble Map, D-18):** Location = `'State Map'[state_name]`, Latitude = `'State Map'[centroid_lat]`, Longitude = `'State Map'[centroid_lon]`, Bubble size = `_Measures[Total Revenue]`, Bubble colour (diverging gradient `#0072B2` -> `#E69F00` -> `#D55E00`) = `_Measures[Late Delivery Rate]`. **Tooltip page:** `Tooltip - State Detail` (fields: `_Measures[Total Orders]`, `_Measures[Average Review Score]`, `_Measures[Late Delivery Rate]`, `_Measures[Total Revenue]`). Auto-zoom = `On`; Legend = `Off`. Expected via `'State Map'`: `SP = 5,165,782 BRL` (`41,130` orders, `4.49%` late, `4.17` stars), `RJ = 1,811,484 BRL` (`12,698` orders, `12.11%` late, `3.88` stars), `AL = 80,315 BRL` (`21.41%` late hotspot).
- **P1-V3 (`lineChart`):** X = `'Dim Date'[year_month]`, Y = `_Measures[Total Revenue]`. **Visual-level filter:** `'Dim Date'[is_analysis_window] = TRUE` (`2017-01..2018-08`). Expected: `2017-01 = 120,098 BRL`, `2017-11 = 1,003,862 BRL` peak, `2018-08 = 848,860 BRL`.
- **P1-V4 (`clusteredBarChart`):** Values = `_Measures[On-Time Review Score]` (`4.29`, `#0072B2`) and `_Measures[Late Delivery Review Score]` (`2.27`, `#D55E00`). Direct data labels `On` (2 decimals).
- **P1-V5 (`clusteredBarChart`):** Y = `'Dim Product'[category_english]`, X = `_Measures[Total Revenue]`. **Visual-level Top-N filter:** Top `10` on `'Dim Product'[category_english]` by `_Measures[Total Revenue]`. **Tooltip page:** `Tooltip - Category Detail`. Expected #1: `health_beauty = 1,255,695 BRL`, #2: `watches_gifts = 1,198,185 BRL`, #10: `garden_tools = 481,010 BRL`.
- **Interactions:** Turn **Off** `P1-V4` -> `P1-V5`/`P1-V2` cross-highlighting; keep Bubble Map / Bar / Line -> KPI Strip cross-filtering **On**.
- **One-Sentence Insight Callouts:**
  - **P1-C1:** `Southeast states (SP 5.17M, RJ 1.81M, MG 1.57M BRL) generate 63% of revenue (**Observed**).`
  - **P1-C2:** `Only 3.04% of buyers repeat, making Olist revenue predominantly acquisition-driven (**Observed**).`
  - **P1-C3:** `Late orders (6.77%) coincide with a 2.02-star review drop from 4.29 to 2.27 (**Observed**, correlation).`

---

## Page 2 — Revenue & Payment Intelligence

- **Single Question:** How does monthly revenue momentum compare across rolling, MoM, and YoY views, and how do payments reconcile?
- **So-What Subtitle:** Sales stabilized near 0.90M BRL/month in 2018 with credit cards carrying 78% of value and a +165K BRL gap from zero-item orders.
- **Page-Level Filters:** None (`D-17`).
- **Slicers (`3`):** `Dim Date[year_month]` (`Month`), `State Map[state_code]` (`State`), `Dim Product[category_english]` (`Category`).
- **KPI Strip (`1`):** `Total Revenue` (`13,494,401 BRL`), `GMV` (`15,735,527 BRL`), `Delivered Revenue` (`13,221,498 BRL`), `Average Order Value` (`137 BRL`), `Payment Reconciliation Net Gap` (`165,319 BRL`).
- **Content Visuals (`4`, Hero = Monthly Revenue & Rolling 3M Combo):** `P2-V2` Combo Chart, `P2-V3` MoM & YoY Line Chart, `P2-V4` Payment Mix Bar, `P2-V5` Monthly & YTD Table.

### Layout Table (Page 2)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P2-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P2-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P2-H0 | `textbox` | 96 | 16 | 568 | 56 | Revenue & Payment Intelligence | Sales stabilized near 0.90M BRL/month in 2018 while credit cards carried 78% of payment value. |
| P2-S1 | `slicer` | 680 | 16 | 184 | 56 | Month | — |
| P2-S2 | `slicer` | 880 | 16 | 184 | 56 | State | — |
| P2-S3 | `slicer` | 1080 | 16 | 184 | 56 | Category | — |
| P2-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Full-Dataset Sales KPI Strip | Full dataset totals (D-17) |
| P2-V2 | `lineClusteredColumnComboChart` | 96 | 184 | 768 | 200 | Rolling 3-Month Revenue Peaked Above 2.97M BRL in May 2018 | Monthly bars + 3-month rolling line (2017-01..2018-08 analysis window) |
| P2-V3 | `lineChart` | 880 | 184 | 384 | 200 | Aug 2018 Grew +49.38% YoY After -3.32% MoM | Monthly & annual growth rates (2017-03..2018-08; excludes Feb 2017 +103.97% ramp) |
| P2-V4 | `clusteredBarChart` | 96 | 400 | 480 | 184 | Credit Cards Carry 12.35M BRL Across 75,618 Orders | Valid-order payment value by method sorted descending |
| P2-V5 | `tableEx` | 592 | 400 | 672 | 184 | 2018 YTD Reached 7.34M BRL Through Aug 2018 | Monthly revenue, YTD cumulative sum, MoM and YoY (2017-01..2018-08) |
| P2-C1 | `textbox` | 96 | 600 | 384 | 64 | Momentum Peak | — |
| P2-C2 | `textbox` | 496 | 600 | 376 | 64 | Payment Mix | — |
| P2-C3 | `textbox` | 888 | 600 | 376 | 64 | Reconciliation Audit | — |
| P2-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce (2016–2018, CC BY-NC-SA 4.0) \| Currency: BRL (revenue, not profit) \| Cards show full dataset (D-17) |

### Fields, Filters & Expected Values (Page 2)
- **P2-V1 (`cardVisual`):** `_Measures[Total Revenue]` (`13,494,401 BRL`), `_Measures[GMV]` (`15,735,527 BRL`), `_Measures[Delivered Revenue]` (`13,221,498 BRL`), `_Measures[Average Order Value]` (`137 BRL`), `_Measures[Payment Reconciliation Net Gap]` (`165,319 BRL`).
- **P2-V2 (`lineClusteredColumnComboChart`):** X = `'Dim Date'[year_month]`, Column Y = `_Measures[Total Revenue]`, Line Y = `_Measures[Rolling 3-Month Revenue]`. **Visual-level filter:** `'Dim Date'[is_analysis_window] = TRUE`. Expected `2018-08`: Rolling 3M = `2,590,170 BRL`.
- **P2-V3 (`lineChart`):** X = `'Dim Date'[year_month]`, Y = `_Measures[Revenue MoM Growth]`, `_Measures[Revenue YoY Growth]`. **Visual-level filters:** `'Dim Date'[is_analysis_window] = TRUE` AND `'Dim Date'[year_month] >= "2017-03"` (`2017-03..2018-08`, excluding the initial `2017-02` `+103.97%` ramp spike so the Y-axis stays readable). Expected: `2017-03` MoM = `+50.37%`, `2018-08` MoM = `-3.32%`, YoY = `+49.38%`.
- **P2-V4 (`clusteredBarChart`):** Y = `'Fact Payments'[payment_type]`, X = `SUM('Fact Payments'[payment_value])`. **Visual-level filter:** `'Fact Payments'[is_revenue_order] = TRUE`. Tooltip = `DISTINCTCOUNT('Fact Payments'[order_id])`. Expected: `credit_card = 12,350,043 BRL` (`75,618`), `boleto = 2,826,802 BRL` (`19,539`).
- **P2-V5 (`tableEx`):** `'Dim Date'[year_month]`, `_Measures[Total Revenue]`, `_Measures[YTD Revenue]`, `_Measures[Revenue MoM Growth]`, `_Measures[Revenue YoY Growth]`. **Visual-level filter:** `'Dim Date'[is_analysis_window] = TRUE`. Expected `2018-08` YTD = `7,341,037 BRL`.
- **Interactions:** Keep `Category` slicer interaction **Off** on `P2-V4` (`Dim Product` does not filter `Fact Payments` per D-11).
- **One-Sentence Insight Callouts:**
  - **P2-C1:** `Rolling 3-month revenue peaked above 2.97M BRL in May 2018 before cooling to 2.59M BRL (**Derived**).`
  - **P2-C2:** `Credit cards account for 12.35M BRL (`75,618` valid orders), ahead of boleto at 2.83M BRL (**Observed**).`
  - **P2-C3:** `The +165,319 BRL payment gap reflects 775 zero-item orders rather than missing item prices (**Observed**, D-15).`

---

## Page 3 — Product & Geographic Performance

- **Single Question:** Which product categories, SKUs, and customer states drive revenue concentration?
- **So-What Subtitle:** Top 10 SKUs generate 450K BRL (3.34% share) across broad categories while SP buyers drive 5.17M BRL.
- **Page-Level Filters:** None (`D-17`).
- **Slicers (`3`):** `Dim Date[year_month]` (`Month`), `State Map[state_code]` (`State`), `Dim Product[category_english]` (`Category`).
- **KPI Strip (`1`):** `Total Revenue` (`13,494,401 BRL`), `Top-10 Products Revenue` (`450,386 BRL`), `Top-10 Products Revenue Share` (`3.34%`), `Total Orders` (`98,199`).
- **Content Visuals (`4`, Hero = Top 10 Customer States Bar):** `P3-V2` Top 15 Categories Bar, `P3-V3` Top 10 Customer States Bar (Hero, moved from Overview, `'State Map'[state_code]`, D-19), `P3-V4` Top 10 Cities Table, `P3-V5` Top 15 Products Table.

### Layout Table (Page 3)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P3-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P3-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P3-H0 | `textbox` | 96 | 16 | 568 | 56 | Product & Geographic Performance | Top 10 SKUs hold 3.34% (450K BRL) while SP buyers drive 5.17M BRL (`State Map`, D-19). |
| P3-S1 | `slicer` | 680 | 16 | 184 | 56 | Month | — |
| P3-S2 | `slicer` | 880 | 16 | 184 | 56 | State | — |
| P3-S3 | `slicer` | 1080 | 16 | 184 | 56 | Category | — |
| P3-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Full-Dataset Product & Geography KPIs | Full dataset totals (D-17) |
| P3-V2 | `clusteredBarChart` | 96 | 184 | 576 | 200 | Top 15 Categories Span Health Beauty (1.26M) to Office (274K) | Sorted descending by revenue (retains 'uncategorized') |
| P3-V3 | `clusteredBarChart` | 688 | 184 | 576 | 200 | SP Buyers Lead at 5.17M BRL Ahead of RJ (1.81M) and MG (1.57M) | Top 10 customer states descending (`State Map`, D-19) |
| P3-V4 | `tableEx` | 96 | 400 | 576 | 184 | Sao Paulo Leads Cities at 1.90M BRL Ahead of Rio (986K) | Top 10 customer cities by total revenue (full dataset, D-19) |
| P3-V5 | `tableEx` | 688 | 400 | 576 | 184 | Top 15 Products Account for Strictly Long-Tail Share | Ranked strictly at SKU grain (`Revenue Rank (Product)`) |
| P3-C1 | `textbox` | 96 | 600 | 384 | 64 | Long-Tail Catalogue | — |
| P3-C2 | `textbox` | 496 | 600 | 376 | 64 | Supply Concentration | — |
| P3-C3 | `textbox` | 888 | 600 | 376 | 64 | Urban Demand | — |
| P3-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce (2016–2018, CC BY-NC-SA 4.0) \| Currency: BRL (revenue, not profit) \| Cards show full dataset (D-17) |

### Fields, Filters, Tooltips & Expected Values (Page 3)
- **P3-V1 (`cardVisual`):** `_Measures[Total Revenue]` (`13,494,401 BRL`), `_Measures[Top-10 Products Revenue]` (`450,386 BRL`), `_Measures[Top-10 Products Revenue Share]` (`3.34%`), `_Measures[Total Orders]` (`98,199`).
- **P3-V2 (`clusteredBarChart`):** Y = `'Dim Product'[category_english]`, X = `_Measures[Total Revenue]`. **Tooltip page:** `Tooltip - Category Detail` (`_Measures[Category Revenue Contribution]`). **Visual-level Top-N filter:** Top `15` on `'Dim Product'[category_english]` by `_Measures[Total Revenue]`. Expected: `health_beauty = 1,255,695 BRL` (`9.31%`).
- **P3-V3 (`clusteredBarChart` — moved from Overview, D-19):** Y = `'State Map'[state_code]`, X = `_Measures[Total Revenue]`. **Tooltip page:** `Tooltip - State Detail`. **Visual-level Top-N filter:** Top `10` on `'State Map'[state_code]` by `_Measures[Total Revenue]`. Expected: `SP = 5,165,782 BRL`, `RJ = 1,811,484 BRL`, `MG = 1,573,269 BRL` (matches Page 1 map and `expected_kpis.csv` `state_SP`).
- **P3-V4 (`tableEx`):** `'Dim Customer'[customer_city]`, `'State Map'[state_code]`, `_Measures[Total Revenue]`, `_Measures[Total Orders]`, `_Measures[Late Delivery Rate]`. **Visual-level Top-N filter:** Top `10` on `'Dim Customer'[customer_city]` by `_Measures[Total Revenue]`. Expected #1: `sao paulo, SP = 1,897,854 BRL`.
- **P3-V5 (`tableEx`):** `'Dim Product'[product_id]`, `'Dim Product'[category_english]`, `_Measures[Total Revenue]`, `_Measures[Total Orders]`, `_Measures[Revenue Rank (Product)]`. **Visual-level Top-N filter:** Top `15` on `'Dim Product'[product_id]` by `_Measures[Total Revenue]`.
- **Interactions:** Standard cross-filtering between `P3-V2..V5` using `'State Map'[state_code]` (`Dim Customer`) per D-19.
- **One-Sentence Insight Callouts:**
  - **P3-C1:** `Top 10 products contribute 450K BRL (just 3.34% share), proving a broad catalogue (**Derived**).`
  - **P3-C2:** `SP buyer demand totals 5.17M BRL (`Dim Customer`), while SP sellers ship 8.63M BRL across Brazil (**Observed**).`
  - **P3-C3:** `Sao Paulo city alone contributes 1.90M BRL ahead of Rio de Janeiro at 985.6K BRL (**Observed**).`

---

## Page 4 — Customer & RFM Intelligence

- **Single Question:** How dependent is revenue on one-time buyers versus repeat customer segments?
- **So-What Subtitle:** 96.96% of valid customers placed a single order (92,102 buyers, 12.74M BRL), leaving acquisition as the primary volume driver.
- **Page-Level Filters:** None (`D-17`).
- **Slicers (`2`):** `Dim Date[year_month]` (`Month`), `State Map[state_code]` (`State`).
- **KPI Strip (`1`):** `Unique Customers` (`94,983`), `Repeat Customer Rate` (`3.04%`), `RFM Customer Count` (`94,990`), `Average Monetary Revenue` (`142 BRL`).
- **Content Visuals (`3`, Hero = RFM Segment Bar):** `P4-V2` RFM Segments Bar (Hero), `P4-V3` Frequency Band Column Chart, `P4-V4` RFM Segment Table.

### Layout Table (Page 4)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P4-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P4-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P4-H0 | `textbox` | 96 | 16 | 768 | 56 | Customer & RFM Intelligence | Single-order buyers make up 96.96% of customers and 12.74M BRL of scored spend. |
| P4-S1 | `slicer` | 880 | 16 | 184 | 56 | Month | — |
| P4-S2 | `slicer` | 1080 | 16 | 184 | 56 | State | — |
| P4-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Full-Dataset Customer KPI Strip | Full dataset totals (D-17; Customer RFM is a pre-computed snapshot) |
| P4-V2 | `clusteredBarChart` | 96 | 184 | 672 | 200 | One-Time Tiers Hold 92,102 Buyers While Champions Number 956 | RFM segments sorted descending by customer count |
| P4-V3 | `clusteredColumnChart` | 784 | 184 | 480 | 200 | 92,102 Placed 1 Order vs 2,888 Repeat Buyers | Frequency bands across 94,990 RFM customers |
| P4-V4 | `tableEx` | 96 | 400 | 1168 | 184 | Champions Spend 327 BRL on Average Across 956 Repeat Buyers | Segment count, mean recency, mean spend, and total spend |
| P4-C1 | `textbox` | 96 | 600 | 384 | 64 | Repeat Scarcity | — |
| P4-C2 | `textbox` | 496 | 600 | 376 | 64 | Top Tier | — |
| P4-C3 | `textbox` | 888 | 600 | 376 | 64 | Base Gap Note | — |
| P4-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce (2016–2018, CC BY-NC-SA 4.0) \| Currency: BRL (revenue, not profit) \| Cards show full dataset (D-17) |

### Fields, Filters & Expected Values (Page 4)
- **P4-V1 (`cardVisual`):** `_Measures[Unique Customers]` (`94,983`), `_Measures[Repeat Customer Rate]` (`3.04%`), `_Measures[RFM Customer Count]` (`94,990`), `AVERAGE('Customer RFM'[monetary_revenue])` (`142 BRL`).
- **P4-V2 (`clusteredBarChart`):** Y = `'Customer RFM'[rfm_segment]`, X = `_Measures[RFM Customer Count]`. Tooltip = `SUM('Customer RFM'[monetary_revenue])`. Expected: `Dormant One-Time = 22,958`, `Recent One-Time = 22,039`, `Champions / Loyal Repeaters = 956`.
- **P4-V3 (`clusteredColumnChart`):** X = `'Customer RFM'[frequency_band]`, Y = `_Measures[RFM Customer Count]`. Expected: `1_order = 92,102`, `2_orders = 2,652`, `3plus_orders = 236`.
- **P4-V4 (`tableEx`):** `'Customer RFM'[rfm_segment]`, `_Measures[RFM Customer Count]`, `AVERAGE('Customer RFM'[recency_days])`, `AVERAGE('Customer RFM'[monetary_revenue])`, `SUM('Customer RFM'[monetary_revenue])`.
- **Interactions:** Turn **Off** `Month` slicer (`Dim Date`) interaction onto `P4-V2`, `P4-V3`, `P4-V4` (`'Customer RFM'` has no date relationship); `State Map` filters `Dim Customer` -> `Customer RFM` cleanly.
- **One-Sentence Insight Callouts:**
  - **P4-C1:** `Single-order buyers (`92,102`) generate 12.74M BRL compared with 750K BRL from repeat buyers (**Observed**).`
  - **P4-C2:** `Champions/Loyal Repeaters (`956` customers) represent 1.01% of buyers and 312.8K BRL (**Derived**).`
  - **P4-C3:** `RFM scores all `94,990` valid customers vs `94,983` itemed customers due to 7 zero-item buyers (**Observed**, D-14).`

---

## Page 5 — Customer Cohort Retention — **BLOCKED**

- **Status:** **BLOCKED — Do not build cohort matrix visuals on `'dwh v_cohort_retention'`.**
- **Reason (Power Query Navigation Blocker):** If `dwh v_cohort_retention` loads `PostgreSQL.Database("localhost", "olist_retail")` without navigating into `{[Schema="dwh", Item="v_cohort_retention"]}[Data]`, the table exposes only navigation metadata columns (`'dwh v_cohort_retention'[Name]`, `'dwh v_cohort_retention'[Data]`, `'dwh v_cohort_retention'[Schema]`, `'dwh v_cohort_retention'[Item]`, `'dwh v_cohort_retention'[Kind]`).
- **Single Question:** What share of monthly customer cohorts returns to place another order in months 1 through 12 (when unblocked)?
- **So-What Subtitle:** Blocked until the cohort query navigation step is fixed; PostgreSQL SQL confirms Month-1 retention averages 0.45%.
- **Page-Level Filters:** None.
- **Slicers (`0`):** Disabled while blocked (keep navigation rail + Clear filters active).
- **KPI Strip (`1`):** Verified Repeat Customer KPIs (`Unique Customers = 94,983`, `Repeat Customer Rate = 3.04%`, `RFM Customer Count = 94,990`).
- **Content Visuals (`2`):** Blocked Status Banner (`P5-V2`, Hero), Reserved Cohort Matrix Container (`P5-V3`).

### Layout Table (Page 5)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P5-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P5-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P5-H0 | `textbox` | 96 | 16 | 1168 | 56 | Customer Cohort Retention (BLOCKED) | Blocked because the cohort model table loads database navigation metadata instead of cohort rows; SQL Month-1 retention averages 0.45%. |
| P5-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Existing Repeat Customer Benchmarks | Full dataset verified measures while cohort matrix is blocked (D-17) |
| P5-V2 | `textbox` | 96 | 184 | 1168 | 112 | BLOCKED: Fix Power Query Navigation Step in dwh v_cohort_retention | — |
| P5-V3 | `textbox` | 96 | 312 | 1168 | 272 | Reserved Visual Slot: Monthly Cohort Retention Matrix (Unblocked Later) | Select Schema dwh and Item v_cohort_retention before binding cohort matrix columns |
| P5-C1 | `textbox` | 96 | 600 | 576 | 64 | Model Blocker Status | — |
| P5-C2 | `textbox` | 688 | 600 | 576 | 64 | Verified SQL Reference | — |
| P5-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce (2016–2018, CC BY-NC-SA 4.0) \| Status: BLOCKED in SemanticModel \| SQL ref: KPI-22 M1 retention = 0.45% |

### Fields, Filters & Expected Values (Page 5)
- **P5-V1 (`cardVisual` — only valid existing fields):** `_Measures[Unique Customers]` (`94,983`), `_Measures[Repeat Customer Rate]` (`3.04%`), `_Measures[RFM Customer Count]` (`94,990`).
- **Blocked Navigation Columns Present (Do NOT Bind to Visuals):** `'dwh v_cohort_retention'[Name]`, `'dwh v_cohort_retention'[Data]`, `'dwh v_cohort_retention'[Schema]`, `'dwh v_cohort_retention'[Item]`, `'dwh v_cohort_retention'[Kind]`.
- **SQL Expected Reference (`expected_page_values.csv` & `expected_kpis.csv`):** KPI-22 Month-1 Retention = `0.004516` (`0.45%`); e.g. `2017-01` M1 = `0.40%`, `2017-03` M1 = `0.51%`.
- **Interactions:** None active while blocked (`N1` navigation remains active).
- **One-Sentence Insight Callouts:**
  - **P5-C1:** `Page 5 cohort matrix stays unbuilt until `'dwh v_cohort_retention'` navigates past metadata columns (**Observed** model gap).`
  - **P5-C2:** `PostgreSQL SQL confirms Month-1 retention averages 0.45% across 2017–2018 cohorts (**Derived**, KPI-22).`

---

## Page 6 — Delivery & Customer Experience

- **Single Question:** Where do late deliveries happen most often, and how severely do they depress review scores?
- **So-What Subtitle:** Late deliveries (6.77% overall, peaking at 21.41% in AL and 12.11% in RJ) coincide with a 2.02-star review drop.
- **Page-Level Filters:** None (`D-17`).
- **Slicers (`2`):** `Dim Date[year_month]` (`Month`), `State Map[state_code]` (`State`).
- **KPI Strip (`1`):** `Average Delivery Days` (`12.56`), `Late Delivery Rate` (`6.77%`), `Average Delay Days` (`-11.88`), `Average Review Score` (`4.09`), `On-Time Review Score` (`4.29`), `Late Delivery Review Score` (`2.27`).
- **Content Visuals (`4`, Hero = Monthly Late Delivery Rate Line):** `P6-V2` Monthly Late Rate Line (Hero), `P6-V3` Review Score On-Time vs Late Bar, `P6-V4` Review Score Distribution Column, `P6-V5` Top 15 States by Late Rate Bar.

### Layout Table (Page 6)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P6-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P6-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P6-H0 | `textbox` | 96 | 16 | 768 | 56 | Delivery & Customer Experience | Late deliveries (6.77%) cluster in AL/MA/RJ and coincide with a 2.02-star drop. |
| P6-S1 | `slicer` | 880 | 16 | 184 | 56 | Month | — |
| P6-S2 | `slicer` | 1080 | 16 | 184 | 56 | State | — |
| P6-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Full-Dataset Delivery & Review KPIs | Full dataset totals (D-17, D-13, D-16) |
| P6-V2 | `lineChart` | 96 | 184 | 768 | 200 | Monthly Late Delivery Rate Averages 6.77% Across Known Deliveries | Late delivery percentage by month (2017-01..2018-08 analysis window) |
| P6-V3 | `clusteredBarChart` | 880 | 184 | 384 | 200 | Late Deliveries Score 2.27 vs 4.29 On-Time | Mean latest score (`#0072B2` On-Time, `#D55E00` Late) |
| P6-V4 | `clusteredColumnChart` | 96 | 400 | 576 | 184 | 53.77% of Late Orders Leave 1 Star vs 6.62% On-Time | 1-star & 5-star review share by timeliness (5-star: 62.27% On-Time vs 16.53% Late) |
| P6-V5 | `clusteredBarChart` | 688 | 400 | 576 | 184 | AL Leads Late Rate at 21.41% Ahead of MA (17.36%) and RJ (12.11%) | Top 15 customer states descending (`State Map`, D-19) |
| P6-C1 | `textbox` | 96 | 600 | 384 | 64 | Score Penalty | — |
| P6-C2 | `textbox` | 496 | 600 | 376 | 64 | Geographic SLA Gap | — |
| P6-C3 | `textbox` | 888 | 600 | 376 | 64 | Speed Buffer | — |
| P6-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce (2016–2018, CC BY-NC-SA 4.0) \| Calendar-date rule (D-13, D-16) \| Cards full dataset (D-17) |

### Fields, Filters & Expected Values (Page 6)
- **P6-V1 (`cardVisual`):** `_Measures[Average Delivery Days]` (`12.56`), `_Measures[Late Delivery Rate]` (`6.77%`), `_Measures[Average Delay Days]` (`-11.88`), `_Measures[Average Review Score]` (`4.09`), `_Measures[On-Time Review Score]` (`4.29`), `_Measures[Late Delivery Review Score]` (`2.27`).
- **P6-V2 (`lineChart`):** X = `'Dim Date'[year_month]`, Y = `_Measures[Late Delivery Rate]`, colour `#D55E00`. **Visual-level filter:** `'Dim Date'[is_analysis_window] = TRUE`.
- **P6-V3 (`clusteredBarChart`):** `_Measures[On-Time Review Score]` (`4.29`, `#0072B2`) and `_Measures[Late Delivery Review Score]` (`2.27`, `#D55E00`).
- **P6-V4 (`clusteredColumnChart`):** Axis = `'Fact Reviews'[is_late]` (`"On-Time"` `#0072B2`, `"Late"` `#D55E00`), Legend = `'Fact Reviews'[review_score]` (`1` vs `5` stars), Value = `COUNT('Fact Reviews'[review_id])` shown as **Percent of column total**. **Visual-level filters:** `'Fact Reviews'[is_latest_order_review] = TRUE`, `'Fact Reviews'[is_late_known] = TRUE`, `'Fact Reviews'[review_score] IN {1, 5}`. Expected shares: **1-Star = `53.77%` Late vs `6.62%` On-Time**; **5-Star = `16.53%` Late vs `62.27%` On-Time**.
- **P6-V5 (`clusteredBarChart`):** Y = `'State Map'[state_code]`, X = `_Measures[Late Delivery Rate]`. Tooltips = `_Measures[Average Delivery Days]`, `_Measures[Total Orders]`. **Visual-level Top-N filter:** Top `15` on `'State Map'[state_code]` by `_Measures[Late Delivery Rate]`. Expected top 3: `AL = 21.41%`, `MA = 17.36%`, `SE = 15.18%` (`RJ = 12.11%`, `SP = 4.49%` per D-19).
- **Interactions:** All state visuals share `'State Map'[state_code]` (`Dim Customer[customer_state]`, D-19), slicing `'Fact Orders'` and `'Fact Reviews'` consistently.
- **One-Sentence Insight Callouts:**
  - **P6-C1:** `53.77% of late orders leave 1 star vs 6.62% on-time, while 5-star share drops from 62.27% to 16.53% (**Derived**).`
  - **P6-C2:** `Northeast states (`AL 21.41%`, `MA 17.36%`, `SE 15.18%`) and `RJ` (`12.11%`) exceed double the `6.77%` average (**Observed**).`
  - **P6-C3:** `Orders arrive `11.88` days ahead of promise on average despite `12.56`-day mean transit (**Observed**).`

---

## Page 7 — Forecast & Strategy (`Simulated`)

- **Single Question:** What is the verified 6-month baseline revenue forecast, and how sensitive is projected revenue to simulated retention and delivery assumptions?
- **So-What Subtitle:** Naive wins backtesting (15.00% WAPE, 5,093,161 BRL baseline); What-If sliders illustrate assumption-driven upside only.
- **Page-Level Filters:** None (`D-09` uses `'Forecast Monthly'` on 19 dense months `2017-02..2018-08` + 6-month forecast `2018-09..2019-02`).
- **Slicers (`3` What-If sliders in fixed top-right slot):**
  1. `'Param Repeat Lift pp'[Param Repeat Lift pp]` (`0..5`, step `0.5`, default `0`) — `Repeat Lift (pp)`
  2. `'Param Late Reduction pp'[Param Late Reduction pp]` (`0..5`, step `0.5`, default `0`) — `Late Reduction (pp)`
  3. `'Param Late Save Rate'[Param Late Save Rate]` (`0..1`, step `0.05`, default `0.20`) — `Late Save Rate` (**Assumption**)
- **KPI Strip (`1`):** 6M Baseline Forecast (`5,093,161 BRL`), 3 slider parameter values, Simulated Scenario Uplift (`0` at `0/0/0.2`; `98,693 BRL` at `2/2/0.2`), Simulated Projected Revenue (`5,093,161` / `5,191,854 BRL`).
- **Content Visuals (`3`, Hero = History & Forecast Line Chart):** `P7-V2` History & 6M Forecast Line Chart (Hero), `P7-V3` Backtest Model Comparison Table, `P7-V4` Mandatory Disclaimer Box (`34` words).

### Layout Table (Page 7)
| ID | Visual Type | `x` | `y` | `width` | `height` | Visible Title | Visible Subtitle |
|---|---|---:|---:|---:|---:|---|---|
| P7-N1 | `pageNavigator` | 16 | 16 | 64 | 592 | — | Vertical page navigation rail (Pages 1–7) |
| P7-N2 | `actionButton` | 16 | 616 | 64 | 88 | Clear filters | Reset report slicers bookmark |
| P7-H0 | `textbox` | 96 | 16 | 568 | 56 | Forecast & Strategy (Simulated) | Naive leads backtesting (15.00% WAPE; 5,093,161 BRL baseline); sliders show simulated assumptions only. |
| P7-S1 | `slicer` | 680 | 16 | 184 | 56 | Repeat Lift (pp) | — |
| P7-S2 | `slicer` | 880 | 16 | 184 | 56 | Late Reduction (pp) | — |
| P7-S3 | `slicer` | 1080 | 16 | 184 | 56 | Late Save Rate | — |
| P7-V1 | `cardVisual` | 96 | 88 | 1168 | 80 | Baseline & Simulated KPI Strip | Verified 6M baseline forecast alongside assumption-driven simulated scenarios |
| P7-V2 | `lineChart` | 96 | 184 | 1168 | 200 | 6-Month Naive Baseline Projects 5,093,161 BRL (848,860 BRL/Month) | Dense actuals (2017-02..2018-08) vs naive forecast with 80% and 95% intervals (2018-09..2019-02) |
| P7-V3 | `tableEx` | 96 | 400 | 768 | 184 | Naive Leads Backtest at 15.00% WAPE Ahead of Drift (26.55%) | Non-seasonal models evaluated on 3-month holdout (D-09) |
| P7-V4 | `textbox` | 880 | 400 | 384 | 184 | Scenario Disclaimer (Simulated) | — |
| P7-C1 | `textbox` | 96 | 600 | 576 | 64 | Backtest Selection | — |
| P7-C2 | `textbox` | 688 | 600 | 576 | 64 | What-If Sensitivity | — |
| P7-F0 | `textbox` | 96 | 680 | 1168 | 24 | — | Source: Olist Brazilian E-Commerce \| Dense window 2017-02..2018-08 (D-09) \| Scenarios are Simulated, not forecasts |

### Fields, Filters & Expected Values (Page 7)
- **P7-V1 (`cardVisual`):** `SUM('Forecast Monthly'[point_forecast])` (`is_best_model = TRUE`, `series_type = "forecast"`) = `5,093,161 BRL`, `'Param Repeat Lift pp'[Param Repeat Lift pp Value]`, `'Param Late Reduction pp'[Param Late Reduction pp Value]`, `'Param Late Save Rate'[Param Late Save Rate Value]`, `_Measures[Simulated Scenario Uplift BRL]`, `_Measures[Simulated Projected Revenue]`.
- **P7-V2 (`lineChart`):** X = `'Forecast Monthly'[year_month]`, Y = `SUM('Forecast Monthly'[actual_revenue])`, `SUM('Forecast Monthly'[point_forecast])`, `SUM('Forecast Monthly'[lower_80])`, `SUM('Forecast Monthly'[upper_80])`, `SUM('Forecast Monthly'[lower_95])`, `SUM('Forecast Monthly'[upper_95])`. **Visual-level filter:** `'Forecast Monthly'[is_best_model] = TRUE`.
- **P7-V3 (`tableEx`):** `'Forecast Monthly'[model_name]`, `MAX('Forecast Monthly'[backtest_wape])`, `'Forecast Monthly'[is_best_model]`. Expected: `naive = 15.00%` (True), `drift = 26.55%`, `damped_holt = 28.68%`, `linear_trend = 35.12%`.
- **Interactions:** Three What-If slicers filter ONLY `_Measures[Simulated Scenario Uplift BRL]` and `_Measures[Simulated Projected Revenue]`.
- **Visible Scenario Disclaimer (`P7-V4`, `34` words):**
  > Scenario results are an illustration, not a forecast of real impact. The repeat-rate lift, late-order reduction and save rate are assumptions you can change. The only verified input is the baseline forecast.
- **Additional One-Sentence Insight Callouts (`<= 3` total including disclaimer):**
  - **P7-C1:** `Naive outperforms drift (`26.55%`), damped holt (`28.68%`), and linear trend (`35.12%`) at `15.00%` WAPE (**Observed**).`
  - **P7-C2:** `A `+2 pp` repeat lift plus `-2 pp` late reduction at `20%` save illustrates `+98,693 BRL` upside (**Simulated**).`

---

## Custom Report Tooltip Pages (`320 x 240 px`, Hidden)

### Tooltip Page A — `Tooltip - State Detail`
- **Page Setup:** `Allow use as tooltip = On`, **Canvas size** = `Custom (320 x 240)`, **Visibility** = `Hidden`, **Target visuals:** `P1-V2` (Brazil Bubble Map), `P3-V3` (Top 10 Customer States).
- **Layout:**
  - `TS-H0` (`cardVisual`, `16, 12, 288, 36`): `'State Map'[state_name]`
  - `TS-V1` (`cardVisual`, `16, 56, 288, 96`): `2 x 2` grid (`_Measures[Total Revenue]`, `_Measures[Total Orders]`, `_Measures[Late Delivery Rate]`, `_Measures[Average Review Score]`)
  - `TS-V2` (`clusteredBarChart`, `16, 160, 288, 68`): `_Measures[On-Time Review Score]` (`#0072B2`) vs `_Measures[Late Delivery Review Score]` (`#D55E00`)

### Tooltip Page B — `Tooltip - Category Detail`
- **Page Setup:** `Allow use as tooltip = On`, **Canvas size** = `Custom (320 x 240)`, **Visibility** = `Hidden`, **Target visuals:** `P1-V5` (Top 10 Categories), `P3-V2` (Top 15 Categories).
- **Layout:**
  - `TC-H0` (`cardVisual`, `16, 12, 288, 36`): `'Dim Product'[category_english]`
  - `TC-V1` (`cardVisual`, `16, 56, 288, 168`): `2 x 2` grid (`_Measures[Total Revenue]`, `_Measures[Category Revenue Contribution]`, `_Measures[Total Orders]`, `_Measures[Average Order Value]`)
