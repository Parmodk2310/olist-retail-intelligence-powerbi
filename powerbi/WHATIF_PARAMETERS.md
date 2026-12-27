# Power BI Page 7 What-If Parameters Guide (**UNVERIFIED**)

> **Status: UNVERIFIED** — Text instructions only. Nothing in this file has been executed or verified in Power BI Desktop, and no `.pbix` file exists in this repository.
> Source of truth checked: `powerbi/dax/measures_scenarios_dax_query_view.dax` and `powerbi/MODEL_SPEC.md`.

## 1. Overview & Model Scope
`powerbi/dax/measures_scenarios_dax_query_view.dax` defines two **Simulated** measures on `_Measures`:
- `[Simulated Scenario Uplift BRL]`
- `[Simulated Projected Revenue]`

In `powerbi/MODEL_SPEC.md`, the base model has 11 `dwh` tables plus `_Measures`. To run `measures_scenarios_dax_query_view.dax` without error, create **3 disconnected What-If Numeric Range parameter tables** (no relationships to any `dwh` table) in Power BI Desktop via:

**Menu path:** `Modeling` tab -> `Parameters` group -> `New parameter` -> `Numeric range`

- Keep the **default Power BI measure names** ending in `Value` (`[Param Repeat Lift pp Value]`, `[Param Late Reduction pp Value]`, `[Param Late Save Rate Value]`) — do **not** rename them.
- `ValidCustomerBase` is calculated dynamically in DAX from `'Fact Orders'` (`DISTINCTCOUNT('Fact Orders'[customer_key])` where `is_revenue_order = TRUE()`, `94,990` across all valid orders).
- `Param Late Save Rate` (default `0.20`) is an **Assumption, not a measured value**, exposed as a slider instead of hard-coding `0.20`. `HorizonShareOfWindow = 6.0 / 20.0` (6-month forecast horizon vs. 20-month analysis window) is likewise an **Assumption, not a measured value**.

---

## 2. Parameter Reference Table

| # | Table Name | Column Name | Measure Name (Power BI Default) | Data Type | Min | Max | Step (Increment) | Default | Label / Notes |
|---|---|---|---|---|---:|---:|---:|---:|---|
| 1 | `Param Repeat Lift pp` | `'Param Repeat Lift pp'[Param Repeat Lift pp]` | `[Param Repeat Lift pp Value]` | Decimal number | `0` | `5` | `0.5` | `0` | Page 7 simulated repeat-rate lift in percentage points (`PAGE_SPECS.md` explores `0.0..2.0`). |
| 2 | `Param Late Reduction pp` | `'Param Late Reduction pp'[Param Late Reduction pp]` | `[Param Late Reduction pp Value]` | Decimal number | `0` | `5` | `0.5` | `0` | Page 7 simulated late-rate reduction in percentage points (`PAGE_SPECS.md` explores `0.0..3.0`). |
| 3 | `Param Late Save Rate` | `'Param Late Save Rate'[Param Late Save Rate]` | `[Param Late Save Rate Value]` | Decimal number | `0` | `1` | `0.05` | `0.20` | **Assumption, not a measured value** — share of prevented late orders generating a retained order (`0.20` = 20%). |

---

## 3. Numbered Click Steps in Power BI Desktop

### A. Create `Param Repeat Lift pp`
1. Open Power BI Desktop with your assembled model (after the 28 core measures from `powerbi/dax/measures_dax_query_view.dax` are already loaded).
2. In the top ribbon, click the **Modeling** tab.
3. In the **Parameters** group, click **New parameter** -> **Numeric range**.
4. Set the dialog fields:
   - **What will your parameter be called? (Name):** `Param Repeat Lift pp`
   - **Data type:** `Decimal number`
   - **Minimum:** `0`
   - **Maximum:** `5`
   - **Increment:** `0.5`
   - **Default:** `0`
5. Keep **Add slicer to this page** unchecked (or check it only if you are currently on **Page 7 — Forecast & Strategy**).
6. Click **OK**. Power BI creates table `Param Repeat Lift pp`, column `'Param Repeat Lift pp'[Param Repeat Lift pp]`, and measure `[Param Repeat Lift pp Value]`.

### B. Create `Param Late Reduction pp`
7. Click **Modeling** -> **New parameter** -> **Numeric range**.
8. Set the dialog fields:
   - **What will your parameter be called? (Name):** `Param Late Reduction pp`
   - **Data type:** `Decimal number`
   - **Minimum:** `0`
   - **Maximum:** `5`
   - **Increment:** `0.5`
   - **Default:** `0`
9. Keep **Add slicer to this page** unchecked (or check it only on **Page 7 — Forecast & Strategy**).
10. Click **OK**. Power BI creates table `Param Late Reduction pp`, column `'Param Late Reduction pp'[Param Late Reduction pp]`, and measure `[Param Late Reduction pp Value]`.

### C. Create `Param Late Save Rate` (**Assumption, not a measured value**)
11. Click **Modeling** -> **New parameter** -> **Numeric range**.
12. Set the dialog fields:
    - **What will your parameter be called? (Name):** `Param Late Save Rate`
    - **Data type:** `Decimal number`
    - **Minimum:** `0`
    - **Maximum:** `1`
    - **Increment:** `0.05`
    - **Default:** `0.20`
13. Keep **Add slicer to this page** unchecked (or check it only on **Page 7 — Forecast & Strategy**).
14. Click **OK**. Power BI creates table `Param Late Save Rate`, column `'Param Late Save Rate'[Param Late Save Rate]`, and measure `[Param Late Save Rate Value]`.
15. Open **Model view** and confirm none of the 3 parameter tables have any relationship lines (all stay disconnected from `Dim *`, `Fact *`, and `Forecast Monthly`).

### D. Add the Two Simulated Measures
16. Open **DAX Query View**, create a new query tab, and paste `powerbi/dax/measures_scenarios_dax_query_view.dax`.
17. Click **Update model with changes** (and optionally uncomment the `EVALUATE ROW` block at the bottom and click **Run** to preview — DAX Query View requires an `EVALUATE` statement whenever clicking **Run**).
18. In **Model view**, set `[Simulated Scenario Uplift BRL]` and `[Simulated Projected Revenue]` to **Display folder:** `6 Titles, Geography & Simulated Scenarios` and format `"R$ "#,0.00`.
19. On **Page 7 — Forecast & Strategy**, place slicers bound to `'Param Repeat Lift pp'[Param Repeat Lift pp]`, `'Param Late Reduction pp'[Param Late Reduction pp]`, and `'Param Late Save Rate'[Param Late Save Rate]`, and label the scenario visuals **Simulated** (noting `Param Late Save Rate` is an **Assumption, not a measured value**).
