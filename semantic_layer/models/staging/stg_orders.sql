SELECT
    order_id::INTEGER                       AS order_id,
    customer_id::INTEGER                    AS customer_id,
    order_date::DATE                        AS order_date,
    LOWER(status)                           AS order_status,
    LOWER(channel)                          AS sales_channel
FROM {{ ref('raw_orders') }}
