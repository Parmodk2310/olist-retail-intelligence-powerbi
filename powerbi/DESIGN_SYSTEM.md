# Olist Retail Intelligence — Power BI Design System

> **Status:** Design & governance specification (`UNVERIFIED` in Power BI Desktop; text design specification only).

---

## 1. Canvas, 64-px Left Navigation Rail & `8-px` Grid

- **Canvas size:** **`1280 x 720 px`** (`16:9`, `Fit to page`)
- **Spacing baseline:** Strict **`8-px` spacing grid** with **`16 px` outer margins and gutters**
- **Fixed Left Navigation Rail (`64 px` wide):** On **every page (`Pages 1–7`)** in the exact same coordinates:
  - `Px-N1` (`pageNavigator`, vertical stack): `x = 16`, `y = 16`, `width = 64`, `height = 592` (`7` rounded page navigation buttons, active page pill filled `#0072B2` with `#FFFFFF` label)
  - `Px-N2` (`actionButton` `"Clear filters"`): `x = 16`, `y = 616`, `width = 64`, `height = 88` (bound to report-wide clear-slicers bookmark)
- **Content Workspace (`x = 96..1264`, usable width `1168 px`):**

| Zone | `x` | `y` | `width` | `height` | Purpose |
|---|---:|---:|---:|---:|---|
| Header Band (`H0`) | `96` | `16` | `568` or `768` | `56` | Concise page title (`18 pt`) + 1-line "so what" subtitle (`10 pt`) |
| Fixed Slicer Slot (`S1..S3`) | `680 / 880 / 1080` | `16` | `184` each | `56` | Fixed top-right slot (`<= 3` dropdown slicers, `16 px` gutters) |
| KPI Strip (`V1`) | `96` | `88` | `1168` | `80` | Multi-metric `cardVisual` (full-dataset totals per **D-17**) |
| Analytical Workspace (`V2..V5`) | `96` | `184` | `1168` | `400` | **1 Hero visual** + up to **3** supporting visuals (**`<= 4` content visuals**) |
| Insight Callout Row (`C1..C3`) | `96 / 496 / 888` | `600` | `384 / 376 / 376` | `64` | Up to **3** one-sentence insight callouts (`Observed`/`Derived`/`Simulated`) |
| Footer Band (`F0`) | `96` | `680` | `1168` | `24` | Source, `CC BY-NC-SA 4.0` licence, `BRL` currency (revenue, not profit), D-17 scope |

### Standard Content Column Splits (`1168 px` Workspace, `16 px` Gutters)
- **Hero Left + Right Stack (`Overview`):** Left Hero `480 x 400` (`x = 96`) + Right top `672 x 192` (`x = 592, y = 184`) + Right bottom `328 x 192` & `328 x 192` (`y = 392`)
- **65 / 35 Split:** `768` (`x = 96`) + `384` (`x = 880`)
- **50 / 50 Split:** `576` (`x = 96`) + `576` (`x = 688`)
- **3-Callout Strip:** `384` (`x = 96`) + `376` (`x = 496`) + `376` (`x = 888`)

---

## 2. Typography, Titles & Number Formats

- **Font family:** `Segoe UI` (headings/KPI values/active nav pills: `Segoe UI Semibold`; body/labels/footer: `Segoe UI`).
- **Finding-First Visual Titles:** Every chart title states the key takeaway **with a verified number** (e.g., `"Sao Paulo drives 5.17M BRL while Rio faces 12.11% late delivery"`). Chart subtitles carry scope/window notes (`2017-01..2018-08 analysis window`).

| Role | Size | Weight / Face | Usage |
|---|---:|---|---|
| Page Title | `18 pt` | `Segoe UI Semibold` | Concise page headline (`Overview`, `Revenue & Payments`, etc.) |
| "So What" Subtitle | `10 pt` | `Segoe UI` | One-line takeaway beneath page title |
| Card Callout Value | `20–22 pt` | `Segoe UI Semibold` | Primary KPI figure (`Display units = None`) |
| Visual Title | `12 pt` | `Segoe UI Semibold` | Plain-English finding + verified number |
| Chart Subtitle / Slicer Header | `9–10 pt` | `Segoe UI` / `Semibold` | Analysis window or slicer label (`Month`, `Customer State`) |
| Data Labels / Nav Pill / Footer | `9 pt` | `Segoe UI` | Direct bar/point data labels, tooltips, and footer |

### Mandatory Number Formats
| Metric Category | Display Units | Format String | Examples |
|---|---|---|---|
| **Counts** (`Total Orders`, `Unique Customers`, `RFM Customer Count`) | `None` (`1`) | `#,0` | `98,199`, `94,983`, `94,990` |
| **Rates / Shares / WAPE** (`Late Delivery Rate`, `Repeat Customer Rate`, `MoM/YoY`) | `None` (`1`) | `0.00%` | `6.77%`, `3.04%`, `15.00%` |
| **Money (`BRL`)** (`Total Revenue`, `GMV`, `AOV`, `Forecast`, `Uplift`) | `None` (`1`) | `"R$ "#,0` or `#,0 "BRL"` (`0` decimals) | `13,494,401 BRL`, `137 BRL` |
| **Review Scores / Delivery Days** | `None` (`1`) | `0.00` | `4.09`, `4.29`, `2.27`, `12.56` |

> **Full-dataset KPI rule (D-17):** Headline KPI strips always display full-dataset (`all` context) numbers matching `powerbi/expected_kpis.csv` unless a user filters via slicers. Time-window limits (`Dim Date[is_analysis_window] = TRUE`, `2017-01..2018-08`) live strictly on trend visuals as visual-level filters and are stated in that chart's subtitle.

---

## 3. Card, Chart, Map & Tooltip Component Styles

- **Containers & Cards (`border.radius = 8`, `dropShadow` Outer `BottomRight`):** Equal card heights per row, aligned left/right edges across rows, `corner radius = 8 px`, and subtle `dropShadow` (`92%` Light/Warm transparency, `70%` Dark). Metric cards (`card`, `cardVisual`) and slicers use a crisp `1 px` rounded border (`8 px`); data charts (`clusteredBarChart`, `clusteredColumnChart`, `lineChart`, `lineClusteredColumnComboChart`, `map`) disable container borders (`border.show = false`, `radius = 8` surface + subtle shadow) and disable axis gridlines (`gridlineShow = false`, `showAxisTitle = false`) in favour of **direct data labels (`labels.show = true`)**.
- **Navigation Rail (`pageNavigator`, `actionButton`, `bookmarkNavigator`):** Vertical `pageNavigator` (`orientation = 1`, `rectangleRoundedByPixel`, `roundEdge = 8`), active tile `#0072B2` with `#FFFFFF` text; matching `"Clear filters"` `actionButton` at `y = 616`.
- **Brazil Bubble Map (`map`, D-18):** Enabled cleanly using `'State Map'[state_name]`, `'State Map'[centroid_lat]`, and `'State Map'[centroid_lon]` (`dwh.v_state_map` — 27 states averaged strictly inside `lat -33.8..5.3, lon -74.0..-34.8`, preventing offshore auto-zoom failure). `autoZoom = true`, `showZoomButtons = true`, `legend.show = false`, bubble size = `_Measures[Total Revenue]`, bubble colour = `_Measures[Late Delivery Rate]` diverging (`#0072B2` low -> `#E69F00` mid -> `#D55E00` late hotspot), bound to **`Tooltip - State Detail`**.
- **Two Custom Report Tooltip Pages (`320 x 240 px`, hidden):**
  - `Tooltip - State Detail`: bound to Page 1 Bubble Map and Page 3 State Chart (`Total Revenue`, `Total Orders`, `Late Delivery Rate`, `Average Review Score`, mini On-Time vs Late score bars).
  - `Tooltip - Category Detail`: bound to Page 1 Top 10 Categories and Page 3 Top 15 Categories (`Total Revenue`, `Category Revenue Contribution`, `Total Orders`, `Average Order Value`).
- **Tables (`tableEx`):** Solid header (`#1F4E78` Light / `#1E3A5F` Dark / `#292524` Warm) with high-contrast bold headers, zebra row striping, horizontal dividers only (`gridVertical = false`), `rowPadding = 4 px`.

---

## 4. Fixed Semantic Colours & Three Themes

Semantic status colours stay **fixed across all three themes** (Okabe-Ito colour-blind safe):
- **On-Time / Good / Primary:** **`#0072B2`** (Blue; secondary Teal accent **`#009E73`**)
- **Late / Warning / Negative:** **`#D55E00`** (Warm Red-Orange)
- **Neutral / Reference Baseline:** **`#4A5568`** (Light/Warm) / **`#94A3B8`** (Dark)

| Theme File | Page Canvas | Visual Card Surface | Primary Text | Secondary Text | Status / Contrast |
|---|---|---|---|---|---|
| [`powerbi/theme/olist_light.json`](theme/olist_light.json) | `#F8FAFC` | `#FFFFFF` | `#0F172A` | `#334155` | **Recommended Default** (`>= 4.5:1` WCAG AA) |
| [`powerbi/theme/olist_dark.json`](theme/olist_dark.json) | `#0B1120` | `#162032` | `#F8FAFC` | `#CBD5E1` | Executive dark mode (`>= 4.5:1` WCAG AA) |
| [`powerbi/theme/olist_warm.json`](theme/olist_warm.json) | `#FBF7F0` | `#FFFDF9` | `#1C1917` | `#44403C` | Editorial warm paper (`>= 4.5:1` WCAG AA) |

**Recommended Default (`olist_light.json`) — Rationale:** Maximizes contrast for dense `tableEx` grids (`17.85:1` primary text on `#FFFFFF`) and Bing Maps `canvasLight` readability, exports crisply to PDF/HTML screenshots, and preserves unambiguous `#0072B2` / `#D55E00` semantic coding.

---

## 5. Non-Negotiable Governance Rules

1. **No raw column names visible:** Never display `year_month`, `category_english`, `is_late`, `review_score`, `rfm_segment`, or `is_analysis_window` in titles, subtitles, axis labels, card labels, or slicer headers. Use plain English (`"Month"`, `"by month"`, `"Category"`, `"Customer State"`, `"Late vs. On-Time"`).
2. **Clean-centroid Brazil map only (`D-18`):** Geographic maps must bind strictly to `'State Map'` (`dwh.v_state_map` inside `-33.8..5.3` lat, `-74.0..-34.8` lon). Never bind raw `'Dim Geography'[latitude]`/`[longitude]` directly to a map visual.
3. **No technical flag slicers:** Never expose `is_analysis_window`, `is_dense_month`, `is_revenue_order`, `is_latest_order_review`, `is_late_known`, or `is_best_model` as user slicers.
4. **Fixed navigation rail & <= 3 slicers in one fixed slot:** Every page places the `64 px` nav rail at `x = 16`, slicers (`<= 3`) inside `y = 16, h = 56` (`x = 680/880/1080`), and footer at `y = 680, h = 24`.
5. **1 Hero visual, <= 4 content visuals, 1 KPI strip:** Every page features 1 Hero analytical visual plus at most 3 supporting content visuals (`<= 4` content visuals total, excluding the nav rail, header, slicers, KPI strip, callout strip, and footer).
6. **At most 3 one-sentence insight callouts per page:** Crisp, verified plain-English statements (`<= 40` words per callout box).
7. **Every insight claim must match a verified number:** Every figure in titles, subtitles, or callouts must trace directly to `powerbi/expected_kpis.csv`, `powerbi/expected_page_values.csv`, or `powerbi/expected_scenarios.csv`, tagged honestly (`Observed`, `Derived`, `Assumption`, or `Simulated`).
