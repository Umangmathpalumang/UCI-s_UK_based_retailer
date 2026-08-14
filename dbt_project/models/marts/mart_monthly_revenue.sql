select
    date_trunc('month', invoice_date) as month,
    count(distinct invoice_no) as num_orders,
    sum(case when not is_cancellation then line_revenue else 0 end) as revenue,
    sum(case when is_cancellation then abs(line_revenue) else 0 end) as returns_value
from {{ ref('stg_retail_transactions') }}
group by 1
order by 1
