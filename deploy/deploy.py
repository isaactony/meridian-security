"""Creates the workspace and its lakehouse, warehouse and SQL database. Safe to run again.

Run it from any Fabric notebook on a capacity. Items are matched by name.
"""
import time

WORKSPACE = "Meridian Security"
ITEMS = {"lakehouses": "lh_sales", "warehouses": "wh_sales", "sqlDatabases": "sqldb_orders"}


def names(client, url):
    return {i["displayName"]: i["id"] for i in client.get(url).json()["value"]}


def wait_for(client, url, name):
    for _ in range(60):
        if name in names(client, url):
            return names(client, url)[name]
        time.sleep(3)
    raise TimeoutError(name)


def deploy():
    import sempy.fabric as fabric
    client = fabric.FabricRestClient()
    if WORKSPACE not in names(client, "/v1/workspaces"):
        capacity = client.get(f"/v1/workspaces/{fabric.get_workspace_id()}").json()["capacityId"]
        client.post("/v1/workspaces", json={"displayName": WORKSPACE, "capacityId": capacity})
    found = {"workspace": wait_for(client, "/v1/workspaces", WORKSPACE)}
    base = f"/v1/workspaces/{found['workspace']}"
    for kind, name in ITEMS.items():
        if name not in names(client, f"{base}/{kind}"):
            r = client.post(f"{base}/{kind}", json={"displayName": name})
            print(name, r.status_code, r.text[:200])
    for kind, name in ITEMS.items():
        found[name] = wait_for(client, f"{base}/{kind}", name)
    return found
