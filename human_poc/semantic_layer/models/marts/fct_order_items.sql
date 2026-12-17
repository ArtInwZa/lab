-- Grain: one row per order line.
-- depends_on: {{ ref('dim_date') }}
WITH order_items AS (
    SELECT *
    FROM {{ ref('stg_order_items') }}
),
orders AS (
    SELECT *
    FROM {{ ref('stg_orders') }}
),
products AS (
    SELECT *
    FROM {{ ref('stg_products') }}
)
SELECT
    order_items.order_item_id                                           AS order_item_id,
    order_items.order_id                                                AS order_id,
    orders.customer_id                                                  AS customer_id,
    order_items.product_id                                              AS product_id,
    orders.order_date                                                   AS order_date,
    orders.order_status                                                 AS order_status,
    orders.sales_channel                                                AS sales_channel,
    order_items.quantity                                                AS quantity,
    order_items.unit_price                                              AS unit_price,
    (order_items.quantity * order_items.unit_price)::DECIMAL(18, 2)     AS gross_amount,
    order_items.discount_amount                                         AS discount_amount,
    (order_items.quantity * order_items.unit_price
        - order_items.discount_amount)::DECIMAL(18, 2)                  AS net_amount,
    (order_items.quantity * products.unit_cost)::DECIMAL(18, 2)         AS cost_amount
FROM order_items
INNER JOIN orders
    ON order_items.order_id = orders.order_id
INNER JOIN products
    ON order_items.product_id = products.product_id
