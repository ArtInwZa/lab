SELECT
    customer_id,
    customer_name,
    email,
    city,
    country,
    customer_segment,
    signup_date
FROM {{ ref('stg_customers') }}
