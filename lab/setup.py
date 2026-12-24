"""Runs the whole setup. REF is the commit the notebook was started with."""
import sempy.fabric as fabric

client = fabric.FabricRestClient()
ids = deploy()
SERVERS, ENDPOINT = servers(client, ids)
load_lakehouse(spark, client, ids, ENDPOINT, REF)
load_warehouse(connect(*SERVERS["Warehouse"]), REF)
load_database(connect(*SERVERS["SQL database"]), REF)
for name in SERVERS:
    try:
        run_script(connect(*SERVERS[name]), fetch("sql/rules.sql", REF))
        print(name, "rules in place")
    except Exception as e:
        print(name, str(e)[:500])
for name in SERVERS:
    print("==", name)
    for row in play(connect(*SERVERS[name])):
        print(row)
