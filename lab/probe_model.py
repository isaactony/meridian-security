WS = ids["workspace"]
models = ["sm_sales_warehouse", "sm_probe_automatic", "sm_probe_directLakeOnly"]
cn = connect(*SERVERS["Warehouse"])


def ask_all(label):
    for m in models:
        print(label, m, [ask_model(fabric, WS, m, DAX[q])[:230] for q in ("rows and net sales", "cost")])


try:
    become(cn, "north_manager")
    ask_all("before")
    for m in models:
        print(m, refresh(fabric, WS, m))
    ask_all("after")
    time.sleep(20)
    ask_all("20 s later")
    become(cn, None)
    ask_all("no role")
    become(cn, "finance")
    print("finance refresh", refresh(fabric, WS, "sm_probe_automatic"))
    ask_all("finance")
    become(cn, "north_manager")
    ask_all("north again")
finally:
    leave_all(cn)
