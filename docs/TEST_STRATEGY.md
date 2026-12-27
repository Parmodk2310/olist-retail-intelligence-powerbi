# Test Strategy

Principle: a test that was not run does not exist. Report only real output.

## Test pyramid
| Layer | Location | Runs where | Data |
|-------|----------|-----------|------|
| Unit | `tests/unit` | CI + local | Tiny hand-made DataFrames with known answers |
| Data quality | `tests/data_quality` | Local (full data) + CI (fixture) | Processed files / fixture |
| Integration | `tests/integration` | Local; CI with a Postgres service container | Fixture loaded to Postgres |
| SQL tests | `sql/tests` | Local, via a runner script | Warehouse |
| Reconciliation | `tests/integration/test_kpi_consistency.py` | Local | SQL vs Python (and DAX via exported values) |

## Required tests (map to the brief)
| Requirement | Test |
|-------------|------|
| PK uniqueness | Every dim and fact: `COUNT(*) = COUNT(DISTINCT grain cols)` |
| FK integrity | Left join fact->dim, assert zero orphans (or documented count) |
| Null thresholds | Column-level thresholds from DATA_QUALITY_PLAN |
| Accepted values | status, payment_type, states, review_score range |
| Date consistency | purchase <= delivered; negative durations counted |
| Revenue reconciliation | Sum of fact_order_items price equals sum over processed items (valid orders) |
| Order count reconciliation | Valid orders in fact_orders = distinct orders in fact_order_items = processed count |
| Duplicate handling | Rules produce expected rows on fixture with seeded duplicates |
| Fan-out guard | Joining items to payments via the aggregate view leaves item row count and revenue unchanged |
| Python vs SQL | Revenue, orders, customers, AOV, repeat rate, late rate, avg review equal within tolerance |
| SQL vs Power BI | Human step: compare cards to `powerbi/expected_kpis.csv`; record in the reconciliation matrix |
| RFM | Known customers get known scores on fixture; segments partition all customers |
| Forecast | Output length equals horizon; intervals bracket point forecast; backtest metric computed |
| Config | No credentials in code (grep test or pre-commit secret scan) |

## Fixture
`tests/fixtures/`: small CSVs, hand-built to include: a multi-payment order, an order with two reviews, a repeat customer,
a late delivery, a canceled order, a null-category product, duplicate geolocation rows. Expected KPI values computed by hand
and stored in the test. Label the folder as a test fixture, not real data.

## CI (`.github/workflows/ci.yml`)
1. Checkout, set up Python 3.11, cache pip.
2. Install requirements.
3. `ruff check .` and `ruff format --check .`
4. `mypy src`
5. `pytest -m "not requires_full_data"` with coverage
6. Optional job: Postgres service container, load fixture, run SQL tests.
CI badge in README only after CI is actually green.

## SQL validation
Run each SQL file against the fixture in the Postgres CI job (syntax and result checks). `sqlfluff` lint is optional; add only if it is configured and passing.

## Evidence rules
Record command, date, and pass/fail counts for every test run. Never write "all tests pass" without the output.
