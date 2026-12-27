-- Purpose: Export monthly cohort retention matrix (KPI #22).
-- Grain: One row per (cohort_month, month_offset).
-- KPI ID: KPI-22.

SELECT
    cohort_month,
    month_offset,
    cohort_size,
    active_customers,
    retention_rate
FROM dwh.v_cohort_retention
ORDER BY cohort_month, month_offset;
