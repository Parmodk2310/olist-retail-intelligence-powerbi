# DAX Measure Library

Table and column names assume the model in `POWERBI_BUILD_GUIDE.md`. Adjust names, not logic.
Flags are computed in SQL (`is_revenue_order`, `is_delivered`, `is_late`) so DAX stays simple.
Put all measures in a `_Measures` table, one display folder per group.

> Modelling trap: orders sliced by product or seller must be counted from `Fact Order Items`,
> because `Fact Orders` is not filtered by Dim Product or Dim Seller. Hence Total Orders uses the item fact.

## Folder: 1 Core
```DAX
Total Revenue =
CALCULATE ( SUM ( 'Fact Order Items'[price] ), 'Fact Order Items'[is_revenue_order] = TRUE () )

GMV =
CALCULATE (
    SUM ( 'Fact Order Items'[price] ) + SUM ( 'Fact Order Items'[freight_value] ),
    'Fact Order Items'[is_revenue_order] = TRUE ()
)

Total Orders =
CALCULATE (
    DISTINCTCOUNT ( 'Fact Order Items'[order_id] ),
    'Fact Order Items'[is_revenue_order] = TRUE ()
)

Average Order Value = DIVIDE ( [Total Revenue], [Total Orders] )

Unique Customers =
CALCULATE (
    DISTINCTCOUNT ( 'Fact Order Items'[customer_key] ),
    'Fact Order Items'[is_revenue_order] = TRUE ()
)
```

## Folder: 2 Time Intelligence (requires `Dim Date` marked as date table, relationship on purchase date)
```DAX
Revenue Previous Month =
CALCULATE ( [Total Revenue], DATEADD ( 'Dim Date'[date], -1, MONTH ) )

Revenue MoM Growth =
VAR Prev = [Revenue Previous Month]
RETURN IF ( NOT ISBLANK ( Prev ), DIVIDE ( [Total Revenue] - Prev, Prev ) )

Revenue Previous Year =
CALCULATE ( [Total Revenue], SAMEPERIODLASTYEAR ( 'Dim Date'[date] ) )

Revenue YoY Growth =
VAR Prev = [Revenue Previous Year]
RETURN IF ( NOT ISBLANK ( Prev ), DIVIDE ( [Total Revenue] - Prev, Prev ) )

YTD Revenue = TOTALYTD ( [Total Revenue], 'Dim Date'[date] )

Rolling 3-Month Revenue =
CALCULATE (
    [Total Revenue],
    DATESINPERIOD ( 'Dim Date'[date], MAX ( 'Dim Date'[date] ), -3, MONTH )
)
```
Caveat: DATEADD/SAMEPERIODLASTYEAR need a continuous date table; YoY is blank until 12 months of history exist.
Add a flag column `is_analysis_window` to `Dim Date` (D-08) and use it as a visual-level filter on trend charts (`D-17`).

## Folder: 3 Customer
```DAX
Repeat Customer Rate =
VAR CustomersInContext = VALUES ( 'Fact Orders'[customer_key] )
VAR Repeaters =
    COUNTROWS (
        FILTER (
            CustomersInContext,
            CALCULATE ( DISTINCTCOUNT ( 'Fact Orders'[order_id] ), 'Fact Orders'[is_revenue_order] = TRUE () ) >= 2
        )
    )
VAR Total =
    COUNTROWS (
        FILTER (
            CustomersInContext,
            CALCULATE ( DISTINCTCOUNT ( 'Fact Orders'[order_id] ), 'Fact Orders'[is_revenue_order] = TRUE () ) >= 1
        )
    )
RETURN DIVIDE ( Repeaters, Total )
```
This iterates about 96k customers: check performance in Performance Analyzer. If slow, precompute `lifetime_orders` in `dim_customer` and document that the measure then ignores date filters.

## Folder: 4 Delivery & Experience (flags propagated from `Fact Orders` onto `Fact Reviews` so no fact-to-fact join is needed)
```DAX
Average Delivery Days =
CALCULATE ( AVERAGE ( 'Fact Orders'[delivery_days] ), 'Fact Orders'[is_delivered] = TRUE () )

Late Delivery Rate =
VAR KnownDeliveries =
    CALCULATE ( COUNTROWS ( 'Fact Orders' ), 'Fact Orders'[is_late_known] = TRUE () )
VAR LateDeliveries =
    CALCULATE ( COUNTROWS ( 'Fact Orders' ), 'Fact Orders'[is_late_known] = TRUE (), 'Fact Orders'[is_late] = TRUE () )
RETURN
    IF ( KnownDeliveries > 0, DIVIDE ( COALESCE ( LateDeliveries, 0 ), KnownDeliveries ) )

Average Delay Days = AVERAGE ( 'Fact Orders'[delay_days] )

-- Review KPIs use purchase date as the active date basis (Fact Reviews[purchase_date_key] -> Dim Date[date_key]).
Average Review Score =
CALCULATE (
    AVERAGE ( 'Fact Reviews'[review_score] ),
    'Fact Reviews'[is_latest_order_review] = TRUE ()
)

On-Time Review Score =
CALCULATE (
    [Average Review Score],
    'Fact Reviews'[is_late_known] = TRUE (),
    'Fact Reviews'[is_late] = FALSE ()
)

Late Delivery Review Score =
CALCULATE (
    [Average Review Score],
    'Fact Reviews'[is_late_known] = TRUE (),
    'Fact Reviews'[is_late] = TRUE ()
)
```
`Fact Reviews` connects to `dwh.fact_reviews` (`99,224` rows) and filters `is_latest_order_review = TRUE ()` (`98,673` rows, D-06) so the average never double-counts multi-review orders.

## Folder: 5 Product
```DAX
Category Revenue Contribution =
DIVIDE ( [Total Revenue], CALCULATE ( [Total Revenue], ALLSELECTED ( 'Dim Product'[category_english] ) ) )

Revenue Rank (Product) =
RANKX ( ALLSELECTED ( 'Dim Product'[product_id] ), [Total Revenue], , DESC, DENSE )
```

## Folder: 6 Titles & Helpers
```DAX
Title - Revenue Trend =
"Monthly revenue, " & FORMAT ( MIN ( 'Dim Date'[date] ), "mmm yyyy" ) & " to " & FORMAT ( MAX ( 'Dim Date'[date] ), "mmm yyyy" )

Title - State =
"Performance: " & IF ( HASONEVALUE ( 'Dim Customer'[customer_state] ), VALUES ( 'Dim Customer'[customer_state] ), "All states" )
```
Note: All buyer-state slicers and KPIs use `'Dim Customer'[customer_state]` / `'State Map'[state_code]` (D-19). Seller-geography revenue uses the inactive seller relationship: `CALCULATE ( [Total Revenue], USERELATIONSHIP ( 'Fact Order Items'[seller_geography_key], 'Dim Geography'[geography_key] ) )`.

## Validation (mandatory)
For each measure, a SQL query under `sql/kpis/` returns the same number for the same filters (all data, one month, one state, one category).
Record values in the matrix in `KPI_DEFINITIONS.md`. Do not mark a measure done until at least 4 filter contexts match.
