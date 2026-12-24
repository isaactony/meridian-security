import pandas as pd
WS = ids["workspace"]
print("OLS", ask_model(fabric, WS, "sm_sales_onelake", DAX["cost"], role="North manager"))
print("email", ask_model(fabric, WS, "sm_sales_onelake", DAX["an email"], role="North manager"))
print("made up user", ask_model(fabric, WS, "sm_sales_onelake", DAX["regions"], effective_user_name="amara.north@meridian.example"))
upn = ask_model(fabric, WS, "sm_sales_onelake", 'EVALUATE ROW ( "u", USERPRINCIPALNAME () )')[0][0]
print("has my name", "@" in upn)


def allow(regions):
    rows = pd.DataFrame([(upn, r) for r in regions] or [("nobody", "Nowhere")], columns=["user_name", "region"])
    spark.createDataFrame(rows).coalesce(1).write.format("delta").mode("overwrite").save(onelake(ids, "lh_sales", "region_access"))
    fabric.refresh_dataset("sm_sales_onelake", workspace=WS)
    time.sleep(10)


for regions in (["North"], ["South", "East"], []):
    allow(regions)
    print(regions, ask_model(fabric, WS, "sm_sales_onelake", DAX["regions"], role="Regional manager"),
          ask_model(fabric, WS, "sm_sales_onelake", DAX["rows and net sales"], role="Regional manager"))
cn = connect(*SERVERS["Warehouse"])
for b in ("automatic", "directLakeOnly", "directQueryOnly"):
    name = "sm_probe_" + b
    try:
        ensure_model(client, WS, name, definition("sql", SERVERS["Warehouse"], roles=False, behavior=b))
        fabric.refresh_dataset(name, workspace=WS)
    except Exception as e:
        print(b, str(e)[:300])
time.sleep(15)
try:
    for role in (None, "north_manager"):
        become(cn, role)
        for b in ("automatic", "directLakeOnly", "directQueryOnly"):
            print(role, b, [ask_model(fabric, WS, "sm_probe_" + b, DAX[q]) for q in ("rows and net sales", "cost")])
finally:
    leave_all(cn)
print("fallback", ask_model(fabric, WS, "sm_probe_automatic", "EVALUATE INFO.PARTITIONS ()")[:1])
print("why", ask_model(fabric, WS, "sm_probe_automatic", "SELECT * FROM $SYSTEM.TMSCHEMA_DELTA_TABLE_METADATA_STORAGES"))
