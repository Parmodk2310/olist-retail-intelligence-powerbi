# Synthetic Test Fixture (NOT Real Olist Data)

This directory contains a tiny, hand-built **synthetic** 9-table test fixture (not real Olist data) for CI and integration tests.
All expected KPI values asserted in tests are **hand-computed** directly from these synthetic CSVs and stored below and in `tests/integration/test_postgres_fixture.py`.

Seeded edge cases:
- **Repeat customer (`u1`):** orders `o1` (2018-01, delivered on-time) and `o3` (2018-02, delivered late).
- **Canceled order (`o2`):** customer `u2`, item `p2` (50.00 BRL) — excluded from valid revenue/orders.
- **Multi-payment order (`o1`):** `credit_card` (100.00) + `voucher` (15.00) = 115.00 BRL.
- **Multi-review order (`o1`):** `r1` (score 5, 2018-01-16) and `r2` (score 4, 2018-01-17) -> latest is `r2` (4).
- **Multi-item order (`o3`):** item 1 (200.00 + 20.00 freight) + item 2 (50.00 + 15.00 freight) = 250.00 price / 285.00 GMV.
- **Null-category product (`p2`)** and **untranslated category (`p3`, `pc_gamer`)** -> mapped to `uncategorized`.
- **Duplicate geolocation rows & accent variant (`01001`)** + **missing zip in geolocation (`99999`)**.

Hand-computed expected valid KPIs:
- `Total Revenue`: `100.00 + 200.00 + 50.00 = 350.00 BRL`
- `GMV`: `350.00 + (15.00 + 20.00 + 15.00) = 400.00 BRL`
- `Total Orders`: `2` (`o1`, `o3`)
- `Unique Customers`: `1` (`u1`)
- `Average Order Value`: `175.00 BRL`
- `Repeat Customer Rate`: `1.0` (`1 / 1` valid customer has `>= 2` valid orders)
- `Late Delivery Rate`: `0.5` (`1` late [`o3`] out of `2` delivered [`o1`, `o3`])
- `Average Review Score`: `2.5` (`(4 + 1) / 2` using latest review per order)
