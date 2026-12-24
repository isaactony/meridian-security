"""Creates the models and asks them the same questions as different roles."""
import pandas as pd

access = [("amara.north@meridian.example", "North"), ("jonas.coast@meridian.example", "South"), ("jonas.coast@meridian.example", "East")]
spark.createDataFrame(pd.DataFrame(access, columns=["user_name", "region"])).coalesce(1).write.format("delta").mode("overwrite").save(
    onelake(ids, "lh_sales", "region_access"))
WS = ids["workspace"]
folder = f"https://onelake.dfs.fabric.microsoft.com/{WS}/{ids['lh_sales']}"
ensure_model(client, WS, "sm_sales_onelake", definition("onelake", folder, roles=True))
ensure_model(client, WS, "sm_sales_warehouse", definition("sql", SERVERS["Warehouse"], roles=False))
for m in ("sm_sales_onelake", "sm_sales_warehouse"):
    try:
        fabric.refresh_dataset(m, workspace=WS)
    except Exception as e:
        print(m, "refresh", str(e)[:300])
time.sleep(15)
people = [{}, {"role": "North manager"}, {"role": "Regional manager", "effective_user_name": "amara.north@meridian.example"},
          {"role": "Regional manager", "effective_user_name": "jonas.coast@meridian.example"}, {"role": "Regional manager"}]
for who in people:
    print("==", who or "myself, no role")
    for q, dax in DAX.items():
        print("  ", q, ask_model(fabric, WS, "sm_sales_onelake", dax, **who))
print("== the model on the warehouse, while I hold a warehouse role")
cn = connect(*SERVERS["Warehouse"])
try:
    for role in (None, "north_manager", "finance"):
        become(cn, role)
        print("  ", role, [ask_model(fabric, WS, "sm_sales_warehouse", DAX[q]) for q in ("rows and net sales", "cost", "an email")])
finally:
    leave_all(cn)
print("== other ways to the same rows")
for row in sql_and_spark(spark, SERVERS, ids):
    print("  ", row)
print("  ", from_next_door(SERVERS))
for role in (None, "north_manager"):
    print("  ", copy_table(connect(*SERVERS["Warehouse"]), role))
print("  ", guess_masked_email(connect(*SERVERS["Warehouse"]), "C00001"))
