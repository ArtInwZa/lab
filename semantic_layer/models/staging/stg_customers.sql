SELECT
    customer_id::INTEGER                    AS customer_id,
    first_name || ' ' || last_name          AS customer_name,
    LOWER(email)                            AS email,
    city                                    AS city,
    country                                 AS country,
    segment                                 AS customer_segment,
    signup_date::DATE                       AS signup_date
FROM {{ ref('raw_customers') }}
