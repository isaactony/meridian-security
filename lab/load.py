"""Loads the three csv files into the lakehouse, the warehouse and the SQL database."""
import io
import time

import pandas as pd
import requests

TABLES = ("stores", "customers", "sales")


def fetch(path, ref):
    r = requests.get(f"https://raw.githubusercontent.com/isaactony/meridian-security/{ref}/{path}", timeout=60)
    r.raise_for_status()
    return r.text


def onelake(ids, item, table, schema=None):
    folder = f"{schema}/{table}" if schema else table
    return f"abfss://{ids['workspace']}@onelake.dfs.fabric.microsoft.com/{ids[item]}/Tables/{folder}"


def load_lakehouse(spark, client, ids, endpoint_id, ref):
    from pyspark.sql import functions as F
    for t in TABLES:
        df = spark.createDataFrame(pd.read_csv(io.StringIO(fetch(f"data/{t}.csv", ref)), dtype=str))
        if t == "sales":
            df = df.select("order_id", F.col("line_number").cast("int"), F.col("order_date").cast("date"), "store_id", "region",
                           "customer_id", "product_id", F.col("quantity").cast("int"),
                           F.col("net_sales").cast("decimal(12,2)"), F.col("cost_amount").cast("decimal(12,2)"))
        df.coalesce(1).write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(onelake(ids, "lh_sales", t))
    # Ask the SQL endpoint to notice the new tables now
    r = client.post(f"/v1/workspaces/{ids['workspace']}/sqlEndpoints/{endpoint_id}/refreshMetadata", json={})
    for _ in range(30):
        if r.status_code != 202 or client.get(r.headers["Location"]).json().get("status") == "Succeeded":
            return
        time.sleep(2)


def load_warehouse(cn, ref):
    run_script(cn, fetch("sql/tables.sql", ref))
    for t in TABLES:
        run_script(cn, f"INSERT INTO dbo.{t} SELECT * FROM lh_sales.dbo.{t}")


def load_database(cn, ref):
    run_script(cn, fetch("sql/tables.sql", ref))
    for t in TABLES:
        rows = pd.read_csv(io.StringIO(fetch(f"data/{t}.csv", ref)), dtype=str)
        cur = cn.cursor()
        cur.fast_executemany = True
        cur.executemany(f"INSERT INTO dbo.{t} VALUES ({','.join('?' * len(rows.columns))})", rows.values.tolist())
