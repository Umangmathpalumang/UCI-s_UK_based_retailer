import duckdb
from ucimlrepo import fetch_ucirepo

print("Fetching Online Retail dataset from UCI (id=352, one year of transactions)...")
dataset = fetch_ucirepo(id=352)
df = dataset.data.original

RENAME = {
    "InvoiceNo": "invoice",
    "StockCode": "stockcode",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoicedate",
    "UnitPrice": "price",
    "CustomerID": "customer_id",
    "Country": "country",
}
df = df.rename(columns=RENAME)
print(f"Fetched {len(df)} rows, columns: {list(df.columns)}")

con = duckdb.connect("/home/ubuntu/analytics-pipeline/warehouse.duckdb")
con.execute("CREATE SCHEMA IF NOT EXISTS raw")
con.execute("DROP TABLE IF EXISTS raw.retail_transactions")
con.register("df_view", df)
con.execute("CREATE TABLE raw.retail_transactions AS SELECT * FROM df_view")
print("Loaded into raw.retail_transactions")
con.close()
