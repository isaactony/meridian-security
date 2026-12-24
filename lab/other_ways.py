"""Tries to get past the SQL rules by reading the same data another way, all while my account is in a restricted role."""

COLUMNS = "order_id, order_date, store_id, region, customer_id, net_sales"


def sql_and_spark(spark, servers, ids, role="north_manager"):
    """Rows of the sales table for one role, first through SQL and then straight from the files in OneLake."""
    from pyspark.sql import functions as F
    places = {"Warehouse": ("wh_sales", "dbo"), "SQL endpoint": ("lh_sales", None), "SQL database": ("sqldb_orders", "dbo")}
    rows = []
    for engine, (item, schema) in places.items():
        cn = connect(*servers[engine])
        try:
            become(cn, role)
            files = spark.read.format("delta").load(onelake(ids, item, "sales", schema))
            email = spark.read.format("delta").load(onelake(ids, item, "customers", schema)).orderBy("customer_id").first()["email"]
            rows.append({"table": f"{item}.sales", "rows in SQL": answer_text(attempt(cn, "SELECT COUNT(order_id) FROM dbo.sales")),
                         "rows in Spark": str(files.count()), "cost in SQL": answer_text(attempt(cn, "SELECT SUM(cost_amount) FROM dbo.sales")),
                         "cost in Spark": str(files.agg(F.sum("cost_amount")).first()[0]), "email in Spark": email})
        finally:
            leave_all(cn)
    return rows


def from_next_door(servers, role="north_manager"):
    """The same role in the warehouse, asking the warehouse for tables that belong to the other two items."""
    cn = connect(*servers["Warehouse"])
    try:
        become(cn, role)
        return {t: answer_text(attempt(cn, f"SELECT COUNT(order_id) FROM {t}")) for t in
                ("dbo.sales", "lh_sales.dbo.sales", "sqldb_orders.dbo.sales")}
    finally:
        leave_all(cn)


def copy_table(cn, role):
    """How many rows end up in a copy of the table when this role makes the copy."""
    try:
        become(cn, role)
        attempt(cn, "DROP TABLE IF EXISTS dbo.sales_copy")
        made = attempt(cn, f"CREATE TABLE dbo.sales_copy AS SELECT {COLUMNS} FROM dbo.sales")
        return {"role": role or "no role", "statement": made if made == "done" else reason(made),
                "rows copied": answer_text(attempt(cn, "SELECT COUNT(*) FROM dbo.sales_copy"))}
    finally:
        attempt(cn, "DROP TABLE IF EXISTS dbo.sales_copy")
        leave_all(cn)


def guess_masked_email(cn, customer_id, role="analyst"):
    """Works out a masked address from yes and no answers. The mask changes what is shown, not what WHERE compares."""
    letters = "abcdefghijklmnopqrstuvwxyz0123456789.@-_"
    try:
        become(cn, role)
        shown = attempt(cn, f"SELECT email FROM dbo.customers WHERE customer_id = '{customer_id}'")[0][0]
        found, asked = "", 0
        while True:
            for c in letters:
                asked += 1
                q = f"SELECT COUNT(*) FROM dbo.customers WHERE customer_id = '{customer_id}' AND LEFT(email, {len(found) + 1}) = '{found + c}'"
                if attempt(cn, q)[0][0]:
                    found += c
                    break
            else:
                return {"shown": shown, "worked out": found, "questions": asked}
    finally:
        leave_all(cn)
