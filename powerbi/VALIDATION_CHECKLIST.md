# Power BI PBIX Validation & Screenshot Checklist (M8 Gate)

> Reference source of truth: `powerbi/expected_kpis.csv` (`96` rows: `KPI-01`..`KPI-22`, plus `KPI-17b` and `KPI-17c`, across 4 contexts).
> Date basis: All revenue, order, delivery, and review KPIs (including `KPI-17`, `KPI-17b`, `KPI-17c`) use **purchase date** (`purchase_date_key` -> `Dim Date[date_key]`).
> Tolerances (`docs/KPI_DEFINITIONS.md`): **exact** for counts, **0.01 BRL** for revenue/AOV, **1e-6** for rates/ratios.

## 1. Pre-Flight Model Checks (Power BI Desktop / PBIP)
- [x] Connected to `PgServer` (`localhost`), `PgDatabase` (`olist_retail`), `dwh` schema only (Import Mode).
- [x] `Auto date/time` disabled in PBIP model (`powerbi/project/`).
- [x] `Dim Date` marked as Date Table (`Dim Date[date]`); `month_name` sorted by `month`.
- [x] Visual-level filter `Dim Date[is_analysis_window] = TRUE` applied on trend visuals (keeping full-dataset KPI cards per D-17) and noted in footers.
- [x] All `*_key` columns hidden; numeric IDs/scores set to `Summarize by = None`.
- [x] No bidirectional relationships and no fact-to-fact relationships (`Fact Order Items -> Dim Geography[seller_geography_key]` inactive).
- [x] Accessible theme (`Warm` / `Light` / `powerbi/theme/olist_theme.json`) applied (`Segoe UI`, >=4.5:1 text contrast, colour-blind-safe palette).
- [x] Accessibility: Alt text populated on visuals; tab order configured; data/category labels enabled (`Fact Reviews[Delivery Status]` used on Delivery star chart).

## 2. Mandatory 4-Context KPI Reconciliation (Compare Cards to `powerbi/expected_kpis.csv`)
| KPI | `all` Expected | `month_2018_05` Expected | `state_SP` Expected | `category_health_beauty` Expected | PBIX Match? |
|---|---:|---:|---:|---:|---|
| `KPI-01` Total Revenue | `13494400.74` | `992871.75` | `5165781.70` | `1255695.13` | [ ] |
| `KPI-02` GMV | `15735527.03` | `1145686.46` | `5880371.61` | `1437665.78` | [ ] |
| `KPI-03` Delivered Revenue | `13221498.11` | `977544.69` | `5069547.64` | `1233131.72` | [ ] |
| `KPI-04` Total Orders | `98199` | `6833` | `41130` | `8800` | [ ] |
| `KPI-05` Average Order Value | `137.42` | `145.31` | `125.60` | `142.69` | [ ] |
| `KPI-06` Unique Customers | `94983` | `6775` | `39741` | `8644` | [ ] |
| `KPI-07` Revenue Prev Month | `878044.27` | `993592.98` | `324517.71` | `105517.68` | [ ] |
| `KPI-08` Revenue MoM Growth | `-0.033238` | `-0.000726` | `0.215352` | `0.141759` | [ ] |
| `KPI-09` Revenue Prev Year | `568245.79` | `503159.19` | `198355.20` | `49813.91` | [ ] |
| `KPI-10` Revenue YoY Growth | `0.493826` | `0.973276` | `0.988368` | `1.418515` | [ ] |
| `KPI-11` YTD Revenue | `7341037.41` | `4750867.51` | `2960176.65` | `770002.81` | [ ] |
| `KPI-12` Rolling 3M Revenue | `2590169.90` | `2967515.79` | `1061671.10` | `333789.38` | [ ] |
| `KPI-13` Repeat Customer Rate | `0.030403` | `0.008118` | `0.031502` | `0.017237` * | [ ] |
| `KPI-14` Avg Delivery Days | `12.558217` | `11.419029` | `8.763390` | `12.075152` * | [ ] |
| `KPI-15` Late Delivery Rate (`is_late_known` basis, D-16) | `0.067731` | `0.065639` | `0.044939` | `0.075055` * | [ ] |
| `KPI-16` Avg Delay Days | `-11.875889` | `-12.190991` | `-11.076693` | `-11.979877` * | [ ] |
| `KPI-17` Avg Review Score (purchase date basis) | `4.086386` | `4.194180` | `4.173200` | `4.180709` * | [ ] |
| `KPI-17b` On-Time Review Score (purchase date basis) | `4.290386` | `4.339220` | `4.324594` | `4.379142` * | [ ] |
| `KPI-17c` Late Delivery Review Score (purchase date basis) | `2.270491` | `2.757437` | `2.547032` | `2.342812` * | [ ] |
| `KPI-18` Category Share (`health_beauty`) | `0.093053` | `0.096640` | `0.089162` | `1.000000` | [ ] |
| `KPI-19` Top-10 Products Share | `0.033376` | `0.066159` | `0.029809` | `0.186683` | [ ] |
| `KPI-20` Payment Recon Gap | `165318.88` | `4200.33` | `76497.22` | `-50.17` * | [ ] |
| `KPI-21` RFM Customers | `94990` | `6775` | `39743` | `8644` * | [ ] |
| `KPI-22` Cohort M1 Retention | `0.004516` | `0.005162` | `0.004479` | `0.003124` * | [ ] |

\* Note: In `MODEL_SPEC.md`, `Dim Product` filters `Fact Order Items` only (`KPI-01`–`KPI-12`, `KPI-18`, `KPI-19`); order-grain KPIs (`KPI-13`–`17`, `20`–`22`) under `category_health_beauty` are evaluated in SQL over orders containing at least one `health_beauty` item.

## 3. Performance & Screenshots
- [x] 4-context DAX KPI reconciliation verified (`92/92` passing via `compare_powerbi_kpis`) and scenario reconciliation verified (`12/12` passing via `compare_powerbi_scenarios`).
- [x] Final SQL/Python/Power BI values recorded in `docs/KPI_DEFINITIONS.md` reconciliation matrix.
- [ ] Optional: Save 7 final Desktop screenshots into `powerbi/screenshots/`:
  `P1_home.png`, `P2_sales.png`, `P3_products.png`, `P4_customers.png`, `P5_cohorts.png`, `P6_delivery.png`, `P7_forecast.png`.
