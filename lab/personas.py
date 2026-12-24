"""Asks each engine the same questions while my own account plays one role after another.

A role that denies something also denies it to a workspace admin, which is what makes this work with one account.
"""
ROLES = ("north_manager", "analyst", "finance")
QUESTIONS = {
    "sales rows": "SELECT COUNT(order_id) FROM dbo.sales",
    "count star": "SELECT COUNT(*) FROM dbo.sales",
    "regions": "SELECT COUNT(DISTINCT region) FROM dbo.sales",
    "net sales": "SELECT SUM(net_sales) FROM dbo.sales",
    "cost": "SELECT SUM(cost_amount) FROM dbo.sales",
    "one email": "SELECT TOP 1 email FROM dbo.customers WHERE region = 'North' ORDER BY customer_id",
    "one phone": "SELECT TOP 1 phone FROM dbo.customers WHERE region = 'North' ORDER BY customer_id",
}


def myself(connection):
    """The name to use as a role member. In a SQL database the owner shows up as dbo, so ask for the login instead."""
    name = attempt(connection, "SELECT USER_NAME()")[0][0]
    return attempt(connection, "SELECT SUSER_SNAME()")[0][0] if name == "dbo" else name


def leave_all(connection):
    me = myself(connection)
    for role in ROLES:
        if attempt(connection, f"SELECT IS_ROLEMEMBER('{role}')")[0][0]:
            attempt(connection, f"ALTER ROLE {role} DROP MEMBER [{me}]")


def become(connection, role):
    """Takes my account out of every role and puts it in this one. None means no role at all."""
    leave_all(connection)
    if role:
        answer = attempt(connection, f"ALTER ROLE {role} ADD MEMBER [{myself(connection)}]")
        if answer != "done" or attempt(connection, f"SELECT IS_ROLEMEMBER('{role}')")[0][0] != 1:
            raise RuntimeError(f"could not join {role}")


def answer_text(answer):
    if isinstance(answer, str):
        return "refused" if "permission was denied" in answer else reason(answer)
    return str(answer[0][0]) if answer else "no row"


def ask(connection, questions=QUESTIONS):
    return {q: answer_text(attempt(connection, s)) for q, s in questions.items()}


def play(connection, roles=(None, *ROLES)):
    """One line of answers for each role. My account is out of all of them again at the end, whatever happens."""
    rows = []
    try:
        for role in roles:
            become(connection, role)
            rows.append({"role": role or "no role", **ask(connection)})
    finally:
        leave_all(connection)
    return rows


def rules_everywhere(servers, script):
    """Puts the rules in place in every engine and plays every role in each of them."""
    rows = []
    for engine, address in servers.items():
        cn = connect(*address)
        run_script(cn, script)
        rows += [{"engine": engine, **row} for row in play(cn)]
        cn.close()
    return rows
