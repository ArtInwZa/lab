SELECT
    payment_id::INTEGER                     AS payment_id,
    order_id::INTEGER                       AS order_id,
    payment_date::DATE                      AS payment_date,
    LOWER(payment_method)                   AS payment_method,
    LOWER(payment_status)                   AS payment_status,
    amount::DECIMAL(18, 2)                  AS amount
FROM {{ ref('raw_payments') }}
