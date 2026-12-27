# Project Overview

## Working title
**Olist Retail Intelligence & Revenue Analytics** (repo: `olist-retail-intelligence-powerbi`)

> Naming note: the data is one Brazilian marketplace (2016-2018), not global, and has no cost data,
> so "profitability" cannot be measured. The README title should say what the data supports.
> See DECISIONS D-01.

## Business problem
A marketplace operator has transactional data but no trusted single view of: how revenue is trending,
which categories, regions and sellers drive it, whether customers come back, and whether late
deliveries are hurting review scores. Management needs reconciled KPIs and a short list of actions.

## Objective
Turn the raw Olist CSVs into a reliable analytics stack and a management-ready dashboard:
1. Reproducible Python ETL with validation.
2. PostgreSQL star schema with documented grain.
3. SQL KPI layer that is the source of truth.
4. Power BI semantic model whose KPIs reconcile to SQL.
5. Written findings, each labelled Observed / Derived / Assumption / Simulated.

## Scope
In scope: the 9 Olist tables, revenue-based analysis, RFM, cohort retention, delivery analysis,
simple forecasting with honest backtest, scenario analysis with clearly invented parameters.

Out of scope: profit or margin (no cost data), real-time data, ML-heavy modelling, deployment to Power BI Service,
row-level security.

## Dataset
Olist Brazilian E-Commerce Public Dataset (Kaggle, `olistbr/brazilian-ecommerce`).
- Licence: CC BY-NC-SA 4.0 (non-commercial, share-alike, attribution). Verify on the Kaggle page at download time and record the date in `data/raw/MANIFEST.md`.
- Anonymised; company and partner names replaced. Orders roughly Sep 2016 to Oct 2018.
- Currency: BRL. No currency conversion is performed.
- Raw CSVs are not committed to Git if the licence or size makes it inappropriate; the README gives the download steps.

## Success criteria (what "done" means)
- One command rebuilds processed data and warehouse from raw files.
- SQL, Python and DAX produce the same value for every headline KPI (tolerance documented).
- Automated tests run in CI and pass.
- Seven report pages exist as a real `.pbix`, with screenshots, and each card matches the SQL expected values.
- Every insight traces to a reproducible query or script.

## Audience and what they check
A senior engineer or hiring manager reviewing the repo.

## Tech stack
Python 3.11 (pandas, numpy, sqlalchemy, psycopg2-binary, pandera, scikit-learn, statsmodels, matplotlib, seaborn),
PostgreSQL 15+, SQL, Power BI Desktop (Power Query M, DAX), pytest, ruff, mypy, GitHub Actions.

## Deliverables
ETL pipeline, schema and SQL scripts, DAX library, Power Query scripts, 7-page PBIX, screenshots,
data dictionary, KPI docs, architecture doc, tests, README, business insights report,
5-10 minute demo script, resume description.
