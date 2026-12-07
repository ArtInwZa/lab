-- One row per calendar day. The range covers full years from the first to the last order date.
WITH date_bounds AS (
    SELECT
        DATE_TRUNC('year', MIN(order_date))::DATE                           AS start_date,
        (DATE_TRUNC('year', MAX(order_date)) + INTERVAL 1 YEAR - INTERVAL 1 DAY)::DATE AS end_date
    FROM {{ ref('stg_orders') }}
),
date_spine AS (
    SELECT
        UNNEST(GENERATE_SERIES(start_date, end_date, INTERVAL 1 DAY))::DATE AS date_day
    FROM date_bounds
)
SELECT
    date_day                                AS date_day,
    YEAR(date_day)::INTEGER                 AS year_number,
    QUARTER(date_day)::INTEGER              AS quarter_number,
    MONTH(date_day)::INTEGER                AS month_number,
    MONTHNAME(date_day)                     AS month_name,
    DATE_TRUNC('month', date_day)::DATE     AS month_start_date,
    DATE_TRUNC('week', date_day)::DATE      AS week_start_date,
    ISODOW(date_day)::INTEGER               AS day_of_week_number,
    DAYNAME(date_day)                       AS day_name,
    ISODOW(date_day) IN (6, 7)              AS is_weekend
FROM date_spine
