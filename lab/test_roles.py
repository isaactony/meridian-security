"""Puts the rules in place and tests them as each role."""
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
