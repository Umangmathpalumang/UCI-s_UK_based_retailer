# Retail Analytics · RFM Customer Insights

A dbt + DuckDB analytics engineering project: raw transactional data transformed into a dimensional model with RFM (Recency, Frequency, Monetary) customer segmentation, served as an interactive static site with zero persistent app server.

**Live site:** http://140.245.210.94:8503
**dbt docs (model lineage, tests, column docs):** http://140.245.210.94:8502

## Data source

UCI Machine Learning Repository - Online Retail (dataset id 352, https://archive.ics.uci.edu/dataset/352/online+retail). Real transactional data from a UK-based online gift retailer, Dec 2010 to Dec 2011, approximately 542K rows. Anonymized for academic release. Includes genuine data-quality challenges: cancelled orders (invoice numbers prefixed C), missing customer IDs, inconsistent product descriptions.

## Architecture

UCI dataset (via ucimlrepo) -> DuckDB (raw.retail_transactions) -> dbt staging (cleaning, type casting, cancellation flagging) -> dbt marts (dim_customers, dim_products, mart_customer_rfm, mart_monthly_revenue, mart_top_products, mart_country_performance) -> Python/Plotly static site generator (systemd timer, hourly rebuild) -> static HTML with client-side JS, served by plain http.server.

## Why this design

- DuckDB instead of a hosted warehouse: runs as a single local file, zero infrastructure cost, still a real SQL engine dbt treats like any other adapter. Swapping to Snowflake or BigQuery later is a one-line profile change, not a rewrite.
- RFM segmentation as its own mart: Recency, Frequency, and Monetary scores computed via ntile() window functions, combined into five customer segments (Champions, Loyal Customers, At Risk, Needs Attention, Lost).
- dbt tests on every key model: unique/not_null on primary keys, accepted_values on the segment classification.
- Static site instead of a framework: no persistent Node.js or Streamlit process. A Python script queries the marts, renders Plotly charts, and writes one HTML file. A plain http.server serves it, rebuilt hourly by a systemd timer.
- Real, tested client-side interactivity: the customer table (search, segment/country filters, sortable columns) and the day/week/month trend toggle run entirely in the browser against data embedded in the page - no server round-trip, no framework.

## Stack

Python, DuckDB, dbt-duckdb, Plotly, Jinja2, systemd, self-managed Ubuntu VPS

## Running it yourself

1. venv/bin/python load_data.py - fetches the dataset and loads it into DuckDB
2. cd dbt_project && dbt run && dbt test && dbt docs generate - builds the star schema and RFM marts, runs tests, generates docs
3. venv/bin/python build_site.py - generates the static analytics site from the marts

## Possible extensions

- Swap DuckDB for Snowflake or BigQuery to demonstrate cloud warehouse migration
- Add cohort retention analysis alongside RFM
- Add a product-category dimension (the raw data only has free-text descriptions)
- Publish dbt docs output alongside the analytics site under one navigable portal
