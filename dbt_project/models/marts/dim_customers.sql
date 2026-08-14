select
    customer_id,
    any_value(country) as country,
    min(invoice_date) as first_purchase_date,
    max(invoice_date) as last_purchase_date,
    count(distinct invoice_no) as total_orders,
    sum(case when not is_cancellation then line_revenue else 0 end) as lifetime_revenue
from {{ ref('stg_retail_transactions') }}
group by customer_id
