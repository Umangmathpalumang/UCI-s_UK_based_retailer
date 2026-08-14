select
    stock_code,
    max(description) as description,
    sum(quantity) as total_quantity_sold,
    sum(line_revenue) as total_revenue
from {{ ref('stg_retail_transactions') }}
where not is_cancellation
group by stock_code
order by total_revenue desc
