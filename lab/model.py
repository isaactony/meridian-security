"""Two Direct Lake models on the same sales. One reads the files in OneLake, the other goes through the warehouse."""
import base64
import json
import re
import time

TYPES = {"stores": {"store_id": "string", "store_name": "string", "region": "string"},
         "customers": {"customer_id": "string", "full_name": "string", "email": "string", "phone": "string", "region": "string"},
         "sales": {"order_id": "string", "order_date": "dateTime", "store_id": "string", "customer_id": "string",
                   "net_sales": "decimal", "cost_amount": "decimal"},
         "region_access": {"user_name": "string", "region": "string"}}
MEASURES = {"Sales rows": "COUNTROWS ( sales )", "Net sales": "SUM ( sales[net_sales] )", "Cost": "SUM ( sales[cost_amount] )"}
MY_REGIONS = "[region] IN CALCULATETABLE ( VALUES ( region_access[region] ), region_access[user_name] = USERPRINCIPALNAME () )"


def hidden(*columns):
    return [{"name": c, "metadataPermission": "none"} for c in columns]


ROLE_RULES = [
    {"name": "North manager", "modelPermission": "read", "tablePermissions": [
        {"name": "stores", "filterExpression": "[region] = \"North\""},
        {"name": "customers", "filterExpression": "[region] = \"North\"", "columnPermissions": hidden("email", "phone")},
        {"name": "sales", "columnPermissions": hidden("cost_amount")}]},
    {"name": "Regional manager", "modelPermission": "read", "tablePermissions": [
        {"name": "stores", "filterExpression": MY_REGIONS},
        {"name": "customers", "filterExpression": MY_REGIONS},
        {"name": "region_access", "filterExpression": "[user_name] = USERPRINCIPALNAME ()"}]},
]


def definition(kind, source, roles, behavior=None):
    """kind is "onelake" (source is the folder address) or "sql" (source is the server and the database).

    behavior is the model's directLakeBehavior. Left out, the model may choose DirectQuery by itself."""
    tables = [t for t in TYPES if roles or t != "region_access"]
    if kind == "onelake":
        text = f'let Source = AzureStorage.DataLake("{source}", [HierarchicalNavigation=true]) in Source'
    else:
        text = f'let Source = Sql.Database("{source[0]}", "{source[1]}") in Source'

    def table(t):
        entity = {"type": "entity", "entityName": t, "expressionSource": "Source"}
        if kind == "sql":
            entity["schemaName"] = "dbo"
        out = {"name": t, "columns": [{"name": c, "dataType": d, "sourceColumn": c, "summarizeBy": "none"} for c, d in TYPES[t].items()],
               "partitions": [{"name": t, "mode": "directLake", "source": entity}]}
        if t == "sales":
            out["measures"] = [{"name": m, "expression": e} for m, e in MEASURES.items()]
        return out

    model = {"culture": "en-GB", "defaultPowerBIDataSourceVersion": "powerBI_V3",
             "expressions": [{"name": "Source", "kind": "m", "expression": text}],
             "tables": [table(t) for t in tables],
             "relationships": [{"name": f"sales_{t}", "fromTable": "sales", "fromColumn": k, "toTable": t, "toColumn": k}
                               for t, k in (("stores", "store_id"), ("customers", "customer_id"))]}
    if behavior:
        model["directLakeBehavior"] = behavior
    if roles:
        model["roles"] = ROLE_RULES
    parts = {"model.bim": {"compatibilityLevel": 1604, "model": model}, "definition.pbism": {"version": "4.0", "settings": {}}}
    return {"format": "TMSL", "parts": [{"path": p, "payloadType": "InlineBase64",
                                         "payload": base64.b64encode(json.dumps(v).encode()).decode()} for p, v in parts.items()]}


def ensure_model(client, workspace, name, body):
    url = f"/v1/workspaces/{workspace}/semanticModels"

    def found():
        return next((m["id"] for m in client.get(url).json()["value"] if m["displayName"] == name), None)
    model = found()
    r = client.post(f"{url}/{model}/updateDefinition" if model else url,
                    json={"definition": body} if model else {"displayName": name, "definition": body})
    for _ in range(40):
        state = client.get(r.headers["Location"]).json() if r.status_code == 202 else {"status": "Succeeded"}
        if state.get("status") == "Failed":
            raise RuntimeError(f"{name}: {state.get('error')}")
        if state.get("status") == "Succeeded" and found():
            return found()
        time.sleep(3)
    raise TimeoutError(name)


def ask_model(fabric, workspace, model, dax, **who):
    """The answer as plain rows, or the engine's reason for refusing. who can hold role and effective_user_name."""
    try:
        return fabric.evaluate_dax(model, dax, workspace=workspace, **who).values.tolist()
    except Exception as e:
        text = " ".join(str(e).split())
        return "refused: " + re.sub(r"^.*?AdomdCommandActivityId: '[^']*'", "", text)[:300]


DAX = {"rows and net sales": 'EVALUATE ROW ( "rows", [Sales rows], "net", [Net sales] )',
       "regions": "EVALUATE DISTINCT ( stores[region] ) ORDER BY stores[region]",
       "cost": 'EVALUATE ROW ( "cost", [Cost] )',
       "an email": "EVALUATE TOPN ( 1, DISTINCT ( customers[email] ), customers[email], ASC )"}


def ask_as(fabric, workspace, model, label, **who):
    """One line of answers to every question in DAX."""
    row = {"asked as": label}
    for question, dax in DAX.items():
        answer = ask_model(fabric, workspace, model, dax, **who)
        row[question] = "refused" if isinstance(answer, str) else ", ".join(
            dict.fromkeys(str(v) for line in answer for v in line if str(v) not in ("<NA>", "nan"))) or "nothing"
    return row


def dynamic_role(fabric, spark, ids, model="sm_sales_onelake"):
    """Gives my own account other regions in the mapping table and asks the same role again each time."""
    ws, rows = ids["workspace"], []
    me = ask_model(fabric, ws, model, 'EVALUATE ROW ( "me", USERPRINCIPALNAME () )')[0][0]
    try:
        for regions in (["North"], ["South", "East"], []):
            save_managers(spark, ids, [(me, r) for r in regions] or MANAGERS)
            status, _ = refresh(fabric, ws, model)
            if status != "Completed":
                raise RuntimeError(f"refresh: {status}")
            rows.append(ask_as(fabric, ws, model, "Regional manager, mapped to " + (" and ".join(regions) or "nothing"), role="Regional manager"))
    finally:
        save_managers(spark, ids)
        refresh(fabric, ws, model)
    return rows


def warehouse_model(fabric, servers, workspace, model="sm_sales_warehouse"):
    """The model that goes through the warehouse, asked while my account plays each warehouse role."""
    cn, rows = connect(*servers["Warehouse"]), []
    try:
        for role in (None, *ROLES):
            become(cn, role)
            rows.append(ask_as(fabric, workspace, model, role or "no role"))
    finally:
        leave_all(cn)
    return rows
