SELECT
    product_id::INTEGER                     AS product_id,
    product_name                            AS product_name,
    category                                AS category,
    brand                                   AS brand,
    unit_cost::DECIMAL(18, 2)               AS unit_cost,
    list_price::DECIMAL(18, 2)              AS list_price
FROM {{ ref('raw_products') }}
