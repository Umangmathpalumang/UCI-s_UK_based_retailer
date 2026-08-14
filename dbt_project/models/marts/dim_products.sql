select
    stock_code,
    max(description) as description
from {{ ref('stg_retail_transactions') }}
group by stock_code
