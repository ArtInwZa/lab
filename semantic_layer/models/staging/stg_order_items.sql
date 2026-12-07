SELECT
    order_item_id::INTEGER                  AS order_item_id,
    order_id::INTEGER                       AS order_id,
    product_id::INTEGER                     AS product_id,
    quantity::INTEGER                       AS quantity,
    unit_price::DECIMAL(18, 2)              AS unit_price,
    discount_amount::DECIMAL(18, 2)         AS discount_amount
FROM {{ ref('raw_order_items') }}
