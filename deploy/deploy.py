"""Creates the workspace, its lakehouse, warehouse and SQL database, and the lab notebook. Safe to run again.

Run it from any Fabric notebook on a capacity:

    import requests
    exec(requests.get("https://raw.githubusercontent.com/isaactony/meridian-security/main/deploy/deploy.py").text)
    deploy_notebook(deploy())

Items are matched by name.
"""
import base64
import json
import time

import requests

REPO = "isaactony/meridian-security"
NOTEBOOK = "nb_security_lab"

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


def servers(client, found):
    """Where to reach the three SQL engines."""
    base = f"/v1/workspaces/{found['workspace']}"
    props = {n: client.get(f"{base}/{k}/{found[n]}").json()["properties"] for k, n in ITEMS.items()}
    endpoint = props["lh_sales"]["sqlEndpointProperties"]
    return {
        "SQL database": (props["sqldb_orders"]["serverFqdn"], props["sqldb_orders"]["databaseName"]),
        "Warehouse": (props["wh_sales"]["connectionString"], "wh_sales"),
        "SQL endpoint": (endpoint["connectionString"], "lh_sales"),
    }, endpoint["id"]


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


def notebook(steps, ref):
    """Every '# %%' block of the steps file becomes a cell."""
    cells = [c.strip("\n").replace("COMMIT", ref) for c in steps.split("# %%\n")[1:]]
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {"language_info": {"name": "python"}},
            "cells": [{"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None,
                       "source": c.splitlines(keepends=True)} for c in cells]}


def deploy_notebook(found, ref="main"):
    import sempy.fabric as fabric
    client = fabric.FabricRestClient()
    r = requests.get(f"https://raw.githubusercontent.com/{REPO}/{ref}/notebooks/security_lab.py", timeout=60)
    r.raise_for_status()
    body = {"definition": {"format": "ipynb", "parts": [{
        "path": "notebook-content.ipynb", "payloadType": "InlineBase64",
        "payload": base64.b64encode(json.dumps(notebook(r.text, ref)).encode()).decode()}]}}
    url = f"/v1/workspaces/{found['workspace']}/notebooks"
    nb = names(client, url).get(NOTEBOOK)
    r = client.post(f"{url}/{nb}/updateDefinition" if nb else url, json=body if nb else {"displayName": NOTEBOOK, **body})
    if r.status_code >= 300:
        raise RuntimeError(f"notebook: HTTP {r.status_code} {r.text[:300]}")
    return wait_for(client, url, NOTEBOOK)
