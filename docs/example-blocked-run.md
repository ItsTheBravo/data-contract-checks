# Data contract run: bad, 2026-12-04

**BLOCKED: 5 checks failed. Nothing is published.**

30 checks: 25 passed, 5 blocking failures, 0 warnings.

| Dataset | Check | Severity | Observed | Expected |
|---|---|---|---|---|
| distribution | range distribution_pct | error | 1 outside, e.g. 104 | 0 to 100 |
| distribution | freshness week_start | error | latest 2026-11-16 (18 days old) | at most 9 days old on 2026-12-04 |
| store_sales | latest week_start complete | error | 144 rows, 40% of the period before | at least 90% of the period before |
| store_sales | store_id in stores | error | 1 unknown, e.g. S999 | every value in stores |
| store_sales | sales value matches the feed's control total | error | 131,210.61 against 141,052.52 (6.98% apart) | within 0.5% |

<details><summary>Every check</summary>

| Dataset | Check | Result | Observed |
|---|---|---|---|
| control_totals | column dataset_name | pass | ok |
| control_totals | column value_eur | pass | ok |
| control_totals | range value_eur | pass | ok |
| control_totals | row count | pass | 1 rows |
| distribution | column store_id | pass | ok |
| distribution | column week_start | pass | ok |
| distribution | column distribution_pct | pass | ok |
| distribution | range distribution_pct | FAIL | 1 outside, e.g. 104 |
| distribution | unique store_id + week_start | pass | ok |
| distribution | freshness week_start | FAIL | latest 2026-11-16 (18 days old) |
| distribution | row count | pass | 180 rows |
| distribution | store_id in stores | pass | ok |
| store_sales | column store_id | pass | ok |
| store_sales | column week_start | pass | ok |
| store_sales | column product_id | pass | ok |
| store_sales | column units | pass | ok |
| store_sales | column value_eur | pass | ok |
| store_sales | range units | pass | ok |
| store_sales | range value_eur | pass | ok |
| store_sales | unique store_id + week_start + product_id | pass | ok |
| store_sales | freshness week_start | pass | latest 2026-11-30 (4 days old) |
| store_sales | row count | pass | 2,664 rows |
| store_sales | latest week_start complete | FAIL | 144 rows, 40% of the period before |
| store_sales | store_id in stores | FAIL | 1 unknown, e.g. S999 |
| store_sales | sales value matches the feed's control total | FAIL | 131,210.61 against 141,052.52 (6.98% apart) |
| stores | column store_id | pass | ok |
| stores | column store_name | pass | ok |
| stores | column region | pass | ok |
| stores | unique store_id | pass | ok |
| stores | row count | pass | 30 rows |

</details>
