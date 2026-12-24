"""Shows which ways of pretending to be somebody else each SQL engine allows. Cleans up after itself."""
STATEMENTS = ["CREATE USER probe_user WITHOUT LOGIN", "CREATE ROLE probe_role", "EXECUTE AS USER = 'probe_user'",
              "CREATE APPLICATION ROLE probe_app WITH PASSWORD = '{password}'"]


def check_support(servers):
    import secrets
    rows = []
    for engine, (server, database) in servers.items():
        cn = connect(server, database)
        for s in STATEMENTS:
            answer = attempt(cn, s.format(password=secrets.token_urlsafe(24) + "aA1!"))
            rows.append((engine, s.split(" WITH PASSWORD")[0], answer if answer == "done" else reason(answer)))
        for s in ("DROP USER probe_user", "DROP APPLICATION ROLE probe_app", "DROP ROLE probe_role"):
            attempt(cn, s)
        cn.close()
    return rows
