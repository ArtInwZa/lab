SELECT
    product_id,
    product_name,
    category,
    brand,
    unit_cost,
    list_price
FROM {{ ref('stg_products') }}
