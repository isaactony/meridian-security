import pandas as pd
WS = ids["workspace"]
cn = connect(*SERVERS["Warehouse"])


def drop_model(name):
    found = {x["displayName"]: x["id"] for x in client.get(f"/v1/workspaces/{WS}/semanticModels").json()["value"]}
    if name in found:
        client.delete(f"/v1/workspaces/{WS}/semanticModels/{found[name]}")


# The order of the first run: rules, role tests, a new model, a refresh, and then the questions
try:
    for n in range(3):
        leave_all(cn)
        run_script(cn, fetch("sql/rules.sql", REF))
        play(cn)
        m = f"sm_probe_order_{n}"
        ensure_model(client, WS, m, definition("sql", SERVERS["Warehouse"], roles=False))
        done = refresh(fabric, WS, m)
        first = ask_model(fabric, WS, m, DAX["rows and net sales"])
        become(cn, "north_manager")
        print(n, done[:2], "no role", first, "north", ask_model(fabric, WS, m, DAX["rows and net sales"]))
finally:
    leave_all(cn)
for m in [f"sm_probe_order_{n}" for n in range(3)] + ["sm_probe_automatic", "sm_probe_directLakeOnly", "sm_probe_directQueryOnly", "sm_probe_default"]:
    drop_model(m)

# How long a removed region stays visible through the dynamic role
upn = ask_model(fabric, WS, "sm_sales_onelake", 'EVALUATE ROW ( "u", USERPRINCIPALNAME () )')[0][0]
for regions in (["North"], []):
    rows = pd.DataFrame([(upn, r) for r in regions] or [("nobody", "Nowhere")], columns=["user_name", "region"])
    spark.createDataFrame(rows).coalesce(1).write.format("delta").mode("overwrite").save(onelake(ids, "lh_sales", "region_access"))
    print(regions, refresh(fabric, WS, "sm_sales_onelake")[:2], ask_model(fabric, WS, "sm_sales_onelake", DAX["regions"], role="Regional manager"))
