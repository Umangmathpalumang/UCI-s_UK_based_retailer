with source as (
    select * from {{ source('raw', 'retail_transactions') }}
),
cleaned as (
    select
        invoice as invoice_no,
        stockcode as stock_code,
        nullif(trim(description), '') as description,
        quantity,
        try_strptime(invoicedate, '%m/%d/%Y %H:%M') as invoice_date,
        price as unit_price,
        cast(customer_id as bigint) as customer_id,
        country,
        case when invoice like 'C%' then true else false end as is_cancellation,
        quantity * price as line_revenue
    from source
    where quantity != 0
      and customer_id is not null
)
select * from cleaned
