"""Finds out which ways of testing a rule with one account work on each SQL engine."""
import inspect

import sempy.fabric as fabric

ids = deploy()
client = fabric.FabricRestClient()
base = f"/v1/workspaces/{ids['workspace']}"
props = {n: client.get(f"{base}/{k}/{ids[n]}").json().get("properties", {}) for k, n in ITEMS.items()}
end = props["lh_sales"].get("sqlEndpointProperties", {})
servers = {
    "SQL database": (props["sqldb_orders"].get("serverFqdn"), props["sqldb_orders"].get("databaseName")),
    "Warehouse": (props["wh_sales"].get("connectionString"), "wh_sales"),
    "SQL endpoint": (end.get("connectionString"), "lh_sales"),
}
STATEMENTS = [
    "CREATE USER probe_user WITHOUT LOGIN", "CREATE ROLE probe_role", "ALTER ROLE probe_role ADD MEMBER probe_user",
    "EXECUTE AS USER = 'probe_user'", "SELECT CASE WHEN USER_NAME() = 'probe_user' THEN 'impersonated' ELSE 'myself' END",
    "REVERT", "SELECT IS_ROLEMEMBER('db_owner')", "DROP USER probe_user", "DROP ROLE probe_role"]
for engine, (server, database) in servers.items():
    print("==", engine, bool(server))
    try:
        cn = connect(server, database)
    except Exception as e:
        print("no connection", str(e)[:300])
        continue
    for s in STATEMENTS:
        print(f"{s[:62]:<64}", attempt(cn, s))
print("evaluate_dax", inspect.signature(fabric.evaluate_dax))
r = client.get(f"{base}/items/{ids['lh_sales']}/dataAccessRoles")
print("OneLake roles", r.status_code, r.text[:600])
r = client.get(f"{base}/roleAssignments")
print("workspace roles", r.status_code, [(a["principal"]["type"], a["role"]) for a in r.json().get("value", [])])
