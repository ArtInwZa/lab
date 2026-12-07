-- Grain: one row per payment transaction (attempt, success or refund).
-- depends_on: {{ ref('dim_date') }}
WITH payments AS (
    SELECT *
    FROM {{ ref('stg_payments') }}
),
orders AS (
    SELECT *
    FROM {{ ref('stg_orders') }}
)
SELECT
    payments.payment_id                     AS payment_id,
    payments.order_id                       AS order_id,
    orders.customer_id                      AS customer_id,
    payments.payment_date                   AS payment_date,
    payments.payment_method                 AS payment_method,
    payments.payment_status                 AS payment_status,
    payments.amount                         AS amount
FROM payments
INNER JOIN orders
    ON payments.order_id = orders.order_id
