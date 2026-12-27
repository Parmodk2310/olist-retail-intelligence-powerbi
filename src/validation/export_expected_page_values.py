"""Export expected visual values across Pages 1-7 from PostgreSQL warehouse."""

from __future__ import annotations

import argparse
import csv
import logging
import pathlib
import sys

import psycopg2

from src.config import PROJECT_ROOT, get_settings

logger = logging.getLogger(__name__)


def build_expected_page_values(output_path: pathlib.Path) -> int:
    """Query PostgreSQL `dwh` tables and write `powerbi/expected_page_values.csv`."""
    settings = get_settings()
    conn = psycopg2.connect(
        host=settings.pghost,
        port=settings.pgport,
        dbname=settings.pgdatabase,
        user=settings.pguser,
        password=settings.pgpassword.get_secret_value(),
    )
    rows: list[tuple[str, str, str, str]] = []
    try:
        with conn.cursor() as cur:
            # --- Page 1: Executive Overview (D-17 full-dataset KPIs + trend/breakdowns) ---
            p1 = "Page 1 - Executive Overview"
            cur.execute(
                """
                SELECT
                    COALESCE(SUM(price) FILTER (WHERE is_revenue_order), 0.00)::numeric(14,2),
                    COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order),
                    COUNT(DISTINCT customer_key) FILTER (WHERE is_revenue_order),
                    ROUND(
                        SUM(price) FILTER (WHERE is_revenue_order)::numeric
                        / NULLIF(COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order), 0),
                        2
                    ),
                    COALESCE(
                        SUM(price + freight_value) FILTER (WHERE is_revenue_order),
                        0.00
                    )::numeric(14,2),
                    COALESCE(SUM(price) FILTER (WHERE is_delivered), 0.00)::numeric(14,2)
                FROM dwh.fact_order_items;
                """
            )
            tot_rev, tot_orders, uniq_cust, aov, gmv, deliv_rev = cur.fetchone()
            cur.execute(
                """
                SELECT
                    ROUND(
                        (COUNT(*) FILTER (WHERE is_late_known AND is_late))::numeric
                        / NULLIF(COUNT(*) FILTER (WHERE is_late_known), 0),
                        6
                    ),
                    ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::numeric, 6),
                    ROUND(AVG(delay_days) FILTER (WHERE is_delivered)::numeric, 6),
                    COALESCE(
                        SUM(payment_total - (order_price_total + order_freight_total)),
                        0.00
                    )::numeric(14,2)
                FROM dwh.fact_orders;
                """
            )
            late_rate, avg_deliv_days, avg_delay_days, pay_gap = cur.fetchone()
            cur.execute(
                """
                SELECT
                    ROUND(AVG(review_score)::numeric, 6),
                    ROUND(
                        (AVG(review_score) FILTER (WHERE is_late_known AND NOT is_late))::numeric,
                        6
                    ),
                    ROUND(
                        (AVG(review_score) FILTER (WHERE is_late_known AND is_late))::numeric,
                        6
                    )
                FROM dwh.fact_reviews
                WHERE is_latest_order_review;
                """
            )
            avg_rev_score, ontime_rev_score, late_rev_score = cur.fetchone()

            rows.extend(
                [
                    (p1, "KPI Strip (Full Dataset, D-17)", "Total Revenue (BRL)", f"{tot_rev:.2f}"),
                    (p1, "KPI Strip (Full Dataset, D-17)", "Total Orders", f"{tot_orders}"),
                    (p1, "KPI Strip (Full Dataset, D-17)", "Unique Customers", f"{uniq_cust}"),
                    (
                        p1,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Order Value (BRL)",
                        f"{aov:.2f}",
                    ),
                    (
                        p1,
                        "KPI Strip (Full Dataset, D-17)",
                        "Late Delivery Rate (ratio)",
                        f"{late_rate:.6f}",
                    ),
                    (
                        p1,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Review Score",
                        f"{avg_rev_score:.6f}",
                    ),
                    (
                        p1,
                        "Review Score: On-Time vs Late",
                        "On-Time Review Score",
                        f"{ontime_rev_score:.6f}",
                    ),
                    (
                        p1,
                        "Review Score: On-Time vs Late",
                        "Late Delivery Review Score",
                        f"{late_rev_score:.6f}",
                    ),
                ]
            )

            # Monthly trend (visual-level filter is_analysis_window = TRUE)
            cur.execute(
                """
                SELECT
                    dd.year_month,
                    COALESCE(
                        SUM(fi.price) FILTER (WHERE fi.is_revenue_order),
                        0.00
                    )::numeric(14,2) AS rev
                FROM dwh.fact_order_items fi
                JOIN dwh.dim_date dd ON dd.date_key = fi.purchase_date_key
                WHERE dd.is_analysis_window
                GROUP BY dd.year_month
                ORDER BY dd.year_month;
                """
            )
            monthly_rows = cur.fetchall()
            for ym, val in monthly_rows:
                rows.append((p1, "Monthly Revenue Trend (2017-01..2018-08)", ym, f"{val:.2f}"))

            # Top 10 categories (full dataset)
            cur.execute(
                """
                SELECT dp.category_english,
                       SUM(fi.price)::numeric(14,2) AS rev
                FROM dwh.fact_order_items fi
                JOIN dwh.dim_product dp ON dp.product_key = fi.product_key
                WHERE fi.is_revenue_order
                GROUP BY dp.category_english
                ORDER BY rev DESC
                LIMIT 10;
                """
            )
            top10_cats = cur.fetchall()
            for cat, val in top10_cats:
                rows.append((p1, "Top 10 Product Categories by Revenue", cat, f"{val:.2f}"))

            # Top 10 states (canonical customer state = Dim Customer[customer_state], D-19)
            cur.execute(
                """
                WITH st_items AS (
                    SELECT dc.customer_state AS state,
                           SUM(fi.price) FILTER (WHERE fi.is_revenue_order)::numeric(14,2) AS rev,
                           COUNT(DISTINCT fi.order_id) FILTER (WHERE fi.is_revenue_order) AS orders
                    FROM dwh.fact_order_items fi
                    JOIN dwh.dim_customer dc ON dc.customer_key = fi.customer_key
                    GROUP BY dc.customer_state
                ),
                st_orders AS (
                    SELECT dc.customer_state AS state,
                           ROUND(
                               (COUNT(*) FILTER (WHERE fo.is_late_known AND fo.is_late))::numeric
                               / NULLIF(COUNT(*) FILTER (WHERE fo.is_late_known), 0),
                               6
                           ) AS late_rate
                    FROM dwh.fact_orders fo
                    JOIN dwh.dim_customer dc ON dc.customer_key = fo.customer_key
                    GROUP BY dc.customer_state
                ),
                st_sellers AS (
                    SELECT dg.state,
                           SUM(fi.price) FILTER (
                               WHERE fi.is_revenue_order
                           )::numeric(14,2) AS seller_rev
                    FROM dwh.fact_order_items fi
                    JOIN dwh.dim_geography dg ON dg.geography_key = fi.seller_geography_key
                    GROUP BY dg.state
                )
                SELECT i.state, i.rev, i.orders, o.late_rate, COALESCE(s.seller_rev, 0.00)
                FROM st_items i
                JOIN st_orders o USING (state)
                LEFT JOIN st_sellers s USING (state)
                ORDER BY i.rev DESC
                LIMIT 10;
                """
            )
            top10_states = cur.fetchall()
            for st, rev_v, ord_v, lr_v, _ in top10_states:
                rows.append((p1, "Top 10 States by Revenue", st, f"{rev_v:.2f}"))
                rows.append((p1, "Top 10 States Tooltip - Total Orders", st, f"{ord_v}"))
                rows.append((p1, "Top 10 States Tooltip - Late Delivery Rate", st, f"{lr_v:.6f}"))

            # All 27 states for Brazil Bubble Map (State Map via Dim Customer, D-18)
            cur.execute(
                """
                WITH st_items AS (
                    SELECT sm.state_code,
                           sm.state_name,
                           sm.centroid_lat,
                           sm.centroid_lon,
                           COALESCE(
                               SUM(fi.price) FILTER (WHERE fi.is_revenue_order),
                               0.00
                           )::numeric(14,2) AS rev,
                           COUNT(DISTINCT fi.order_id) FILTER (WHERE fi.is_revenue_order) AS orders
                    FROM dwh.v_state_map sm
                    LEFT JOIN dwh.dim_customer dc ON dc.customer_state = sm.state_code
                    LEFT JOIN dwh.fact_order_items fi ON fi.customer_key = dc.customer_key
                    GROUP BY sm.state_code, sm.state_name, sm.centroid_lat, sm.centroid_lon
                ),
                st_orders AS (
                    SELECT dc.customer_state AS state_code,
                           ROUND(
                               (COUNT(*) FILTER (WHERE fo.is_late_known AND fo.is_late))::numeric
                               / NULLIF(COUNT(*) FILTER (WHERE fo.is_late_known), 0),
                               6
                           ) AS late_rate
                    FROM dwh.fact_orders fo
                    JOIN dwh.dim_customer dc ON dc.customer_key = fo.customer_key
                    GROUP BY dc.customer_state
                ),
                st_reviews AS (
                    SELECT dc.customer_state AS state_code,
                           ROUND(AVG(fr.review_score)::numeric, 6) AS avg_score
                    FROM dwh.fact_reviews fr
                    JOIN dwh.dim_customer dc ON dc.customer_key = fr.customer_key
                    WHERE fr.is_latest_order_review
                    GROUP BY dc.customer_state
                )
                SELECT i.state_code, i.state_name, i.centroid_lat, i.centroid_lon,
                       i.rev, i.orders, o.late_rate, r.avg_score
                FROM st_items i
                JOIN st_orders o USING (state_code)
                JOIN st_reviews r USING (state_code)
                ORDER BY i.rev DESC, i.state_code;
                """
            )
            all_27_states = cur.fetchall()
            for st_code, st_name, slat, slon, rev_v, ord_v, lr_v, rev_score_v in all_27_states:
                lbl = f"{st_code} ({st_name})"
                rows.append((p1, "Brazil State Map - Total Revenue (BRL)", lbl, f"{rev_v:.2f}"))
                rows.append(
                    (p1, "Brazil State Map - Late Delivery Rate (ratio)", lbl, f"{lr_v:.6f}")
                )
                rows.append((p1, "Brazil State Map - Total Orders", lbl, f"{ord_v}"))
                rows.append(
                    (p1, "Brazil State Map - Average Review Score", lbl, f"{rev_score_v:.6f}")
                )
                rows.append((p1, "Brazil State Map - Centroid Lat", st_code, f"{slat:.6f}"))
                rows.append((p1, "Brazil State Map - Centroid Lon", st_code, f"{slon:.6f}"))

            # --- Page 2: Revenue & Payment Intelligence ---
            p2 = "Page 2 - Revenue & Payment Intelligence"
            rows.extend(
                [
                    (p2, "KPI Strip (Full Dataset, D-17)", "Total Revenue (BRL)", f"{tot_rev:.2f}"),
                    (p2, "KPI Strip (Full Dataset, D-17)", "GMV (BRL)", f"{gmv:.2f}"),
                    (
                        p2,
                        "KPI Strip (Full Dataset, D-17)",
                        "Delivered Revenue (BRL)",
                        f"{deliv_rev:.2f}",
                    ),
                    (
                        p2,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Order Value (BRL)",
                        f"{aov:.2f}",
                    ),
                    (
                        p2,
                        "KPI Strip (Full Dataset, D-17)",
                        "Payment Reconciliation Net Gap (BRL)",
                        f"{pay_gap:.2f}",
                    ),
                ]
            )
            cur.execute(
                """
                WITH m AS (
                    SELECT dd.year_month, dd.year,
                           COALESCE(
                               SUM(fi.price) FILTER (WHERE fi.is_revenue_order),
                               0.00
                           )::numeric(14,2) AS rev
                    FROM dwh.fact_order_items fi
                    JOIN dwh.dim_date dd ON dd.date_key = fi.purchase_date_key
                    WHERE dd.is_analysis_window
                    GROUP BY dd.year_month, dd.year
                ),
                win AS (
                    SELECT year_month, rev,
                           LAG(rev, 1) OVER (ORDER BY year_month) AS prev_m,
                           LAG(rev, 12) OVER (ORDER BY year_month) AS prev_y,
                           SUM(rev) OVER (
                               ORDER BY year_month
                               ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
                           )::numeric(14,2) AS r3m,
                           SUM(rev) OVER (
                               PARTITION BY year
                               ORDER BY year_month
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                           )::numeric(14,2) AS ytd
                    FROM m
                )
                SELECT year_month, rev, r3m, ytd,
                       CASE
                           WHEN prev_m > 0
                           THEN ROUND(((rev - prev_m) / prev_m)::numeric, 6)
                       END AS mom,
                       CASE
                           WHEN prev_y > 0
                           THEN ROUND(((rev - prev_y) / prev_y)::numeric, 6)
                       END AS yoy
                FROM win ORDER BY year_month;
                """
            )
            for ym, _, r3m, ytd, mom, yoy in cur.fetchall():
                rows.append((p2, "Rolling 3-Month Revenue (2017-01..2018-08)", ym, f"{r3m:.2f}"))
                rows.append((p2, "YTD Revenue Table (2017-01..2018-08)", ym, f"{ytd:.2f}"))
                if mom is not None and ym >= "2017-03":
                    rows.append((p2, "Revenue MoM Growth (2017-03..2018-08)", ym, f"{mom:.6f}"))
                if yoy is not None:
                    rows.append((p2, "Revenue YoY Growth (2017-01..2018-08)", ym, f"{yoy:.6f}"))

            cur.execute(
                """
                SELECT payment_type,
                       SUM(payment_value) FILTER (WHERE is_revenue_order)::numeric(14,2) AS pval,
                       COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order) AS porders
                FROM dwh.fact_payments
                WHERE is_revenue_order
                GROUP BY payment_type
                ORDER BY pval DESC;
                """
            )
            for ptype, pval, pord in cur.fetchall():
                rows.append((p2, "Payment Mix by Type (Payment Value BRL)", ptype, f"{pval:.2f}"))
                rows.append((p2, "Payment Mix Tooltip - Valid Orders", ptype, f"{pord}"))

            # --- Page 3: Product & Geographic Performance ---
            p3 = "Page 3 - Product & Geographic Performance"
            cur.execute(
                """
                SELECT SUM(rev)::numeric(14,2) AS top10_rev,
                       ROUND(
                           SUM(rev)::numeric / NULLIF(%s::numeric, 0),
                           6
                       ) AS top10_share
                FROM (
                    SELECT SUM(price) AS rev
                    FROM dwh.fact_order_items
                    WHERE is_revenue_order
                    GROUP BY product_key
                    ORDER BY rev DESC
                    LIMIT 10
                ) AS top10;
                """,
                (tot_rev,),
            )
            top10_prod_rev, top10_prod_share = cur.fetchone()
            rows.extend(
                [
                    (p3, "KPI Strip (Full Dataset, D-17)", "Total Revenue (BRL)", f"{tot_rev:.2f}"),
                    (
                        p3,
                        "KPI Strip (Full Dataset, D-17)",
                        "Top-10 Products Revenue (BRL)",
                        f"{top10_prod_rev:.2f}",
                    ),
                    (
                        p3,
                        "KPI Strip (Full Dataset, D-17)",
                        "Top-10 Products Revenue Share (ratio)",
                        f"{top10_prod_share:.6f}",
                    ),
                ]
            )
            cur.execute(
                """
                SELECT dp.category_english,
                       SUM(fi.price)::numeric(14,2) AS rev,
                       ROUND(SUM(fi.price)::numeric / NULLIF(%s::numeric, 0), 6) AS share
                FROM dwh.fact_order_items fi
                JOIN dwh.dim_product dp ON dp.product_key = fi.product_key
                WHERE fi.is_revenue_order
                GROUP BY dp.category_english
                ORDER BY rev DESC
                LIMIT 15;
                """,
                (tot_rev,),
            )
            for cat, rev_v, share_v in cur.fetchall():
                rows.append((p3, "Top 15 Categories by Revenue", cat, f"{rev_v:.2f}"))
                rows.append((p3, "Top 15 Categories Tooltip - Contribution", cat, f"{share_v:.6f}"))

            for st, cust_rev, _, _, sell_rev in top10_states:
                rows.append(
                    (
                        p3,
                        "Customer vs Seller Revenue (Top 10 States) - Customer",
                        st,
                        f"{cust_rev:.2f}",
                    )
                )
                rows.append(
                    (
                        p3,
                        "Customer vs Seller Revenue (Top 10 States) - Seller",
                        st,
                        f"{sell_rev:.2f}",
                    )
                )

            cur.execute(
                """
                SELECT dc.customer_city || ', ' || dc.customer_state AS city_label,
                       SUM(fi.price)::numeric(14,2) AS rev
                FROM dwh.fact_order_items fi
                JOIN dwh.dim_customer dc ON dc.customer_key = fi.customer_key
                WHERE fi.is_revenue_order
                GROUP BY dc.customer_city, dc.customer_state
                ORDER BY rev DESC
                LIMIT 10;
                """
            )
            for city_lbl, rev_v in cur.fetchall():
                rows.append((p3, "Top 10 Cities Table (Revenue BRL)", city_lbl, f"{rev_v:.2f}"))

            # --- Page 4: Customer & RFM Intelligence ---
            p4 = "Page 4 - Customer & RFM Intelligence"
            cur.execute(
                """
                WITH c AS (
                    SELECT customer_key,
                           COUNT(DISTINCT order_id) FILTER (WHERE is_revenue_order) AS cnt
                    FROM dwh.fact_orders
                    GROUP BY customer_key
                )
                SELECT ROUND(
                    (COUNT(*) FILTER (WHERE cnt >= 2))::numeric
                    / NULLIF(COUNT(*) FILTER (WHERE cnt >= 1), 0),
                    6
                )
                FROM c;
                """
            )
            rep_rate = cur.fetchone()[0]
            cur.execute(
                "SELECT COUNT(*), ROUND(AVG(monetary_revenue)::numeric, 2) FROM dwh.customer_rfm;"
            )
            rfm_cnt, rfm_avg_mon = cur.fetchone()
            rows.extend(
                [
                    (p4, "KPI Strip (Full Dataset, D-17)", "Unique Customers", f"{uniq_cust}"),
                    (
                        p4,
                        "KPI Strip (Full Dataset, D-17)",
                        "Repeat Customer Rate (ratio)",
                        f"{rep_rate:.6f}",
                    ),
                    (p4, "KPI Strip (Full Dataset, D-17)", "RFM Customer Count", f"{rfm_cnt}"),
                    (
                        p4,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Monetary Revenue (BRL)",
                        f"{rfm_avg_mon:.2f}",
                    ),
                ]
            )
            cur.execute(
                """
                SELECT rfm_segment, COUNT(*), SUM(monetary_revenue)::numeric(14,2)
                FROM dwh.customer_rfm
                GROUP BY rfm_segment
                ORDER BY COUNT(*) DESC;
                """
            )
            for seg, cnt, rev_v in cur.fetchall():
                rows.append((p4, "RFM Segments - Customer Count", seg, f"{cnt}"))
                rows.append((p4, "RFM Segments - Monetary Revenue (BRL)", seg, f"{rev_v:.2f}"))

            cur.execute(
                """
                SELECT frequency_band, COUNT(*)
                FROM dwh.customer_rfm
                GROUP BY frequency_band
                ORDER BY frequency_band;
                """
            )
            for fb, cnt in cur.fetchall():
                rows.append((p4, "Purchase Frequency Bands", fb, f"{cnt}"))

            # --- Page 5: Cohort Retention (BLOCKED in SemanticModel; SQL reference only) ---
            p5 = "Page 5 - Cohort Retention (BLOCKED in Model)"
            cur.execute(
                """
                SELECT cohort_month, ROUND(retention_rate::numeric, 6)
                FROM dwh.v_cohort_retention
                WHERE month_offset = 1 AND cohort_month >= '2017-01'
                ORDER BY cohort_month;
                """
            )
            for cm, ret in cur.fetchall():
                rows.append(
                    (p5, "SQL Reference Month-1 Retention (Blocked in PBIX)", cm, f"{ret:.6f}")
                )

            # --- Page 6: Delivery & Customer Experience ---
            p6 = "Page 6 - Delivery & Customer Experience"
            rows.extend(
                [
                    (
                        p6,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Delivery Days",
                        f"{avg_deliv_days:.6f}",
                    ),
                    (
                        p6,
                        "KPI Strip (Full Dataset, D-17)",
                        "Late Delivery Rate (ratio)",
                        f"{late_rate:.6f}",
                    ),
                    (
                        p6,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Delay Days",
                        f"{avg_delay_days:.6f}",
                    ),
                    (
                        p6,
                        "KPI Strip (Full Dataset, D-17)",
                        "Average Review Score",
                        f"{avg_rev_score:.6f}",
                    ),
                    (
                        p6,
                        "KPI Strip (Full Dataset, D-17)",
                        "On-Time Review Score",
                        f"{ontime_rev_score:.6f}",
                    ),
                    (
                        p6,
                        "KPI Strip (Full Dataset, D-17)",
                        "Late Delivery Review Score",
                        f"{late_rev_score:.6f}",
                    ),
                ]
            )
            cur.execute(
                """
                SELECT dd.year_month,
                       ROUND((COUNT(*) FILTER (WHERE fo.is_late_known AND fo.is_late))::numeric
                             / NULLIF(COUNT(*) FILTER (WHERE fo.is_late_known), 0), 6) AS lr
                FROM dwh.fact_orders fo
                JOIN dwh.dim_date dd ON dd.date_key = fo.purchase_date_key
                WHERE dd.is_analysis_window
                GROUP BY dd.year_month
                ORDER BY dd.year_month;
                """
            )
            for ym, lr in cur.fetchall():
                rows.append((p6, "Monthly Late Delivery Rate (2017-01..2018-08)", ym, f"{lr:.6f}"))

            cur.execute(
                """
                SELECT is_late,
                       ROUND(
                           (COUNT(*) FILTER (WHERE review_score = 1))::numeric
                           / NULLIF(COUNT(*), 0),
                           6
                       ) AS one_star_share,
                       ROUND(
                           (COUNT(*) FILTER (WHERE review_score = 5))::numeric
                           / NULLIF(COUNT(*), 0),
                           6
                       ) AS five_star_share
                FROM dwh.fact_reviews
                WHERE is_latest_order_review AND is_late_known
                GROUP BY is_late
                ORDER BY is_late;
                """
            )
            for is_lt, s1_share, s5_share in cur.fetchall():
                bucket = "Late" if is_lt else "On-Time"
                rows.append(
                    (
                        p6,
                        "Review Score Share (1-Star & 5-Star) by Timeliness",
                        f"1-Star Share ({bucket})",
                        f"{s1_share:.6f}",
                    )
                )
                rows.append(
                    (
                        p6,
                        "Review Score Share (1-Star & 5-Star) by Timeliness",
                        f"5-Star Share ({bucket})",
                        f"{s5_share:.6f}",
                    )
                )

            cur.execute(
                """
                SELECT dc.customer_state AS state,
                       ROUND((COUNT(*) FILTER (WHERE fo.is_late))::numeric
                             / NULLIF(COUNT(*), 0), 6) AS lr,
                       ROUND(AVG(fo.delivery_days)::numeric, 2) AS ddays
                FROM dwh.fact_orders fo
                JOIN dwh.dim_customer dc ON dc.customer_key = fo.customer_key
                WHERE fo.is_late_known
                GROUP BY dc.customer_state
                ORDER BY lr DESC
                LIMIT 15;
                """
            )
            for st, lr, ddays in cur.fetchall():
                rows.append((p6, "Top 15 States by Late Delivery Rate", st, f"{lr:.6f}"))
                rows.append((p6, "Top 15 States Tooltip - Avg Delivery Days", st, f"{ddays:.2f}"))

            # --- Page 7: Forecast & Strategy ---
            p7 = "Page 7 - Forecast & Strategy"
            cur.execute(
                """
                SELECT model_name, MAX(backtest_wape)
                FROM dwh.forecast_monthly
                GROUP BY model_name
                ORDER BY MAX(backtest_wape);
                """
            )
            for mname, wape in cur.fetchall():
                rows.append(
                    (p7, "Backtest Model Comparison (3M Holdout WAPE)", mname, f"{wape:.6f}")
                )

            cur.execute(
                """
                SELECT ROUND(SUM(point_forecast)::numeric, 2)
                FROM dwh.forecast_monthly
                WHERE is_best_model AND series_type = 'forecast';
                """
            )
            fcast_6m = cur.fetchone()[0]
            rows.append(
                (
                    p7,
                    "KPI Strip - Baseline 6M Forecast (naive)",
                    "6M Baseline Forecast (BRL)",
                    f"{fcast_6m:.2f}",
                )
            )

            cur.execute(
                """
                SELECT year_month, series_type,
                       COALESCE(point_forecast, actual_revenue)::numeric(14,2) AS val
                FROM dwh.forecast_monthly
                WHERE is_best_model
                ORDER BY year_month, series_type;
                """
            )
            for ym, stype, val in cur.fetchall():
                rows.append((p7, f"Best Model (naive) Series - {stype}", ym, f"{val:.2f}"))

    finally:
        conn.close()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["page", "visual", "label", "value"])
        writer.writerows(rows)
    logger.info("Wrote %d expected page value rows to %s", len(rows), output_path)
    return len(rows)


def main() -> int:
    """CLI entry point to regenerate `powerbi/expected_page_values.csv`."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description="Export Power BI Page 1-7 expected values from PostgreSQL."
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=PROJECT_ROOT / "powerbi" / "expected_page_values.csv",
    )
    args = parser.parse_args()
    build_expected_page_values(args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
