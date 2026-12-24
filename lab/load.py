"""Loads the three csv files into the lakehouse, the warehouse and the SQL database."""
import io
import time

import pandas as pd
import requests

TABLES = ("stores", "customers", "sales")
# Which made-up manager may see which regions. The dynamic role of the semantic model reads this table.
MANAGERS = (("amara.north@meridian.example", "North"), ("jonas.coast@meridian.example", "South"), ("jonas.coast@meridian.example", "East"))


def fetch(path, ref):
    r = requests.get(f"https://raw.githubusercontent.com/isaactony/meridian-security/{ref}/{path}", timeout=60)
    r.raise_for_status()
    return r.text


def onelake(ids, item, table, schema=None):
    folder = f"{schema}/{table}" if schema else table
    return f"abfss://{ids['workspace']}@onelake.dfs.fabric.microsoft.com/{ids[item]}/Tables/{folder}"


def save_managers(spark, ids, rows=MANAGERS):
    df = spark.createDataFrame(pd.DataFrame(list(rows), columns=["user_name", "region"]))
    df.coalesce(1).write.format("delta").mode("overwrite").save(onelake(ids, "lh_sales", "region_access"))


def load_lakehouse(spark, client, ids, endpoint_id, ref):
    from pyspark.sql import functions as F
    for t in TABLES:
        df = spark.createDataFrame(pd.read_csv(io.StringIO(fetch(f"data/{t}.csv", ref)), dtype=str))
        if t == "sales":
            df = df.select("order_id", F.col("line_number").cast("int"), F.col("order_date").cast("date"), "store_id", "region",
                           "customer_id", "product_id", F.col("quantity").cast("int"),
                           F.col("net_sales").cast("decimal(12,2)"), F.col("cost_amount").cast("decimal(12,2)"))
        df.coalesce(1).write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(onelake(ids, "lh_sales", t))
    save_managers(spark, ids)
    # Ask the SQL endpoint to notice the new tables now
    r = client.post(f"/v1/workspaces/{ids['workspace']}/sqlEndpoints/{endpoint_id}/refreshMetadata", json={})
    for _ in range(30):
        if r.status_code != 202 or client.get(r.headers["Location"]).json().get("status") == "Succeeded":
            return
        time.sleep(2)


def check_counts(cn, ref):
    """A filtered source copies nothing and reports success, so compare every table with its csv file."""
    for t in TABLES:
        want, got = len(pd.read_csv(io.StringIO(fetch(f"data/{t}.csv", ref)), dtype=str)), attempt(cn, f"SELECT COUNT(*) FROM dbo.{t}")[0][0]
        if want != got:
            raise RuntimeError(f"{t}: {got} rows loaded, the file has {want}")


def load_warehouse(cn, lakehouse, ref):
    # The row policy of the lakehouse also filters this copy, so it has to go first. sql/rules.sql puts it back.
    run_script(lakehouse, "DROP SECURITY POLICY IF EXISTS security.region_policy")
    run_script(cn, fetch("sql/tables.sql", ref))
    for t in TABLES:
        run_script(cn, f"INSERT INTO dbo.{t} SELECT * FROM lh_sales.dbo.{t}")
    check_counts(cn, ref)


def load_database(cn, ref):
    run_script(cn, fetch("sql/tables.sql", ref))
    for t in TABLES:
        rows = pd.read_csv(io.StringIO(fetch(f"data/{t}.csv", ref)), dtype=str)
        cur = cn.cursor()
        cur.fast_executemany = True
        cur.executemany(f"INSERT INTO dbo.{t} VALUES ({','.join('?' * len(rows.columns))})", rows.values.tolist())
    check_counts(cn, ref)
