select
    country,
    count(distinct customer_id) as num_customers,
    count(distinct invoice_no) as num_orders,
    sum(case when not is_cancellation then line_revenue else 0 end) as revenue
from {{ ref('stg_retail_transactions') }}
group by country
order by revenue desc
