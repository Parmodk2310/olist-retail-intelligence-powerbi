# Risks and Limitations

## A. Data limitations (go into the README too)
| Limitation | Impact | Handling |
|------------|--------|----------|
| No cost, margin, or fee data | Profit cannot be computed | Revenue-contribution only. Any cost scenario labelled Simulated (D-01) |
| One marketplace, Brazil only, 2016-2018 | Findings do not generalise; not "global" | State in README and page footers |
| Sparse 2016, small early-2017 base, and truncated end of data | Distorts trend, MoM, and inflates early-2018 YoY growth (`+687%` Jan, `+242%` Feb, `+166%` Mar) due to small 2017 denominators (`120k`–`368k BRL`) | Defined analysis window (D-08), partial months flagged, YoY interpreted with base-volume caveat |
| Anonymised; no customer demographics | Segmentation limited to behaviour | RFM only |
| Few repeat customers (`3.04%` valid repeat rate) | Retention and RFM frequency are weak (`96.96%` single-order) | Say so; use banded frequency; do not oversell |
| About 19 dense months (`2017-02..2018-08`) | Seasonality cannot be estimated; forecast shows **no model skill** (`naive` `15.0%` WAPE on 3-month holdout, `12.71%` across 7 rolling-origin folds; all trended models worse); wide intervals | Non-seasonal simple models + 3M holdout & 7-fold rolling-origin backtest (D-09) |
| Review score vs. late delivery (`4.29` vs `2.27`) | Could be misread as causal impact | Label strictly as **Observed correlation, not causation** |
| Review text is Portuguese and mostly empty | No NLP | Out of scope |
| Geolocation at zip-prefix level | No precise mapping | D-07 |

## B. Technical risks
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Join fan-out (payments, reviews, geolocation) inflates revenue | High if careless | Critical | Aggregate first; row-count assertions; grain tests |
| `customer_id` used as customer | Medium | High | D-03; test that repeat rate uses unique id |
| Unverified results reported in docs | Medium | High | Reconciliation checks; require raw command outputs |
| PBIX binary cannot be generated via CLI | Certain | Medium | Text-based PBIP + Power BI Desktop verification (D-12) |
| Kaggle download blocked or needs credentials | Medium | Medium | Manual download path in README.md |
| Windows path, encoding and line-ending issues | Medium | Low | `pathlib`, UTF-8 explicit, `.gitattributes` if needed |
| DAX and SQL definitions drift | Medium | High | Expected-KPI CSV and reconciliation matrix |
| Model bloat in Power BI | Low | Medium | Drop review text, unused columns, integer keys |
| Time-intelligence breaks with a gappy date table | Medium | High | Continuous `dim_date` covering all order dates; marked as date table |
| Overscoping (7 pages, ML, forecasting) | High | High | Build order: SQL first; pages 1-3 before 4-7; cut forecasting depth, not correctness |
| Licence misuse | Low | Medium | CC BY-NC-SA 4.0 attribution; portfolio/non-commercial use only |

## C. Process risks
- Gate skipping: moving ahead without evidence. Mitigation: require test and SQL reconciliation outputs before finalizing docs.
- Documentation written before results exist invents numbers. Mitigation: insights file only after M6 and M8.

## D. What this project cannot prove
It shows engineering and analytical skill on a public dataset. It does not show production operations,
scale (data is about 100k orders), stakeholder management, or real business impact. Do not claim those on a resume.
