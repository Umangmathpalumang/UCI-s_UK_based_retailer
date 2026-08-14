with base as (
    select
        customer_id,
        country,
        lifetime_revenue,
        total_orders,
        last_purchase_date,
        date_diff('day', last_purchase_date, (select max(last_purchase_date) from {{ ref('dim_customers') }})) as recency_days
    from {{ ref('dim_customers') }}
),
scored as (
    select
        *,
        ntile(4) over (order by recency_days desc) as recency_score,
        ntile(4) over (order by total_orders asc) as frequency_score,
        ntile(4) over (order by lifetime_revenue asc) as monetary_score
    from base
),
segmented as (
    select
        *,
        (recency_score + frequency_score + monetary_score) as rfm_total,
        case
            when recency_score >= 3 and frequency_score >= 3 and monetary_score >= 3 then 'Champions'
            when recency_score >= 3 and frequency_score >= 2 then 'Loyal Customers'
            when recency_score <= 2 and frequency_score >= 3 then 'At Risk'
            when recency_score <= 2 and frequency_score <= 2 and monetary_score <= 2 then 'Lost'
            else 'Needs Attention'
        end as customer_segment
    from scored
)
select * from segmented
