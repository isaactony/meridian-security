WS = ids["workspace"]
cn = connect(*SERVERS["Warehouse"])


def north(label, m):
    become(cn, "north_manager")
    print(f"{label:<62}", [ask_model(fabric, WS, m, DAX[q])[:120] for q in ("rows and net sales", "cost")])


def as_role(role, m):
    become(cn, role)
    return refresh(fabric, WS, m)[:2]


try:
    m = "sm_sales_warehouse"
    north("old model as it is", m)
    print(as_role("finance", m)); north("old model, refreshed as finance", m)
    print(as_role(None, m)); north("old model, refreshed with no role", m)
    m = "sm_probe_default"
    become(cn, None)
    ensure_model(client, WS, m, definition("sql", SERVERS["Warehouse"], roles=False))
    print(as_role(None, m)); north("new model without the setting, refreshed with no role", m)
    become(cn, "finance")
    print("off", attempt(cn, "ALTER SECURITY POLICY security.region_policy WITH (STATE = OFF)"))
    print(as_role("finance", m)); north("policy off", m)
    print("on", attempt(cn, "ALTER SECURITY POLICY security.region_policy WITH (STATE = ON)"))
    north("policy on again, model not refreshed", m)
    time.sleep(30); north("30 s later", m)
    print(as_role("finance", m)); north("after a refresh", m)
finally:
    attempt(cn, "ALTER SECURITY POLICY security.region_policy WITH (STATE = ON)")
    leave_all(cn)
