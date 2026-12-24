"""Second round: ways for one account to lose access on purpose."""
import json

ids = deploy()
client = fabric.FabricRestClient()
SETUP = ["DROP TABLE IF EXISTS dbo.probe", "CREATE TABLE dbo.probe (region varchar(10), email varchar(50), cost int)",
         "INSERT INTO dbo.probe VALUES ('North','thabo.nkosi@example.com',10),('South','mia.hall@example.com',20)"]


def hide(value):
    return str(value).replace(me, "<me>")[:230]


def show(cn, s):
    print(f"{hide(s)[:88]:<90}", hide(attempt(cn, s)).replace("[Microsoft][ODBC Driver 18 for SQL Server][SQL Server]", ""))


def region_policy(cn):
    show(cn, "CREATE FUNCTION dbo.probe_rule(@r varchar(10)) RETURNS TABLE WITH SCHEMABINDING AS RETURN SELECT 1 ok WHERE @r='North' AND IS_ROLEMEMBER('probe_role')=1")
    show(cn, "CREATE SECURITY POLICY dbo.probe_policy ADD FILTER PREDICATE dbo.probe_rule(region) ON dbo.probe WITH (STATE=ON)")


def clean(cn):
    for s in ("DROP SECURITY POLICY IF EXISTS dbo.probe_policy", "DROP FUNCTION IF EXISTS dbo.probe_rule", "DROP TABLE IF EXISTS dbo.probe",
              f"ALTER ROLE probe_role DROP MEMBER [{me}]", "DROP ROLE probe_role"):
        attempt(cn, s)


for engine in ("SQL database", "Warehouse"):
    print("==", engine)
    cn = connect(*servers[engine])
    me = attempt(cn, "SELECT USER_NAME()")[0][0]
    login = attempt(cn, "SELECT SUSER_SNAME()")[0][0]
    print("dbo" if me == "dbo" else "a named user")
    member = login if me == "dbo" else me
    if me == "dbo":
        me = login
    for s in SETUP + ["CREATE ROLE probe_role"]:
        attempt(cn, s)
    show(cn, f"ALTER ROLE probe_role ADD MEMBER [{member}]")
    show(cn, "SELECT IS_ROLEMEMBER('probe_role')")
    show(cn, "DENY SELECT ON dbo.probe(cost) TO probe_role")
    show(cn, "SELECT * FROM dbo.probe")
    show(cn, "SELECT region, email FROM dbo.probe")
    show(cn, "ALTER TABLE dbo.probe ALTER COLUMN email ADD MASKED WITH (FUNCTION='email()')")
    show(cn, "SELECT email FROM dbo.probe")
    show(cn, "DENY UNMASK TO probe_role")
    show(cn, "SELECT email FROM dbo.probe")
    show(cn, "REVOKE UNMASK TO probe_role")
    region_policy(cn)
    show(cn, "SELECT region FROM dbo.probe")
    if engine == "SQL database":
        import secrets
        pw = secrets.token_urlsafe(24) + "aA1!"
        print("application role", hide(attempt(cn, f"CREATE APPLICATION ROLE probe_app WITH PASSWORD='{pw}'")))
        show(cn, "GRANT SELECT ON dbo.probe(region, email) TO probe_app")
        show(cn, "ALTER SECURITY POLICY dbo.probe_policy WITH (STATE=OFF)")
        other = connect(*servers[engine])
        print("set app role", hide(attempt(other, f"EXEC sp_setapprole 'probe_app', '{pw}'")))
        for s in ("SELECT USER_NAME()", "SELECT region, email FROM dbo.probe", "SELECT cost FROM dbo.probe"):
            show(other, s)
        other.close()
        attempt(cn, "DROP APPLICATION ROLE probe_app")
    clean(cn)
    print("left over", attempt(cn, "SELECT COUNT(*) FROM sys.objects WHERE name LIKE 'probe%'"))

for path in (f"/v1/workspaces/{ids['workspace']}/items/{ids['lh_sales']}/dataAccessRoles", f"/v1/workspaces/{ids['workspace']}/roleAssignments"):
    try:
        r = client.get(path)
        v = r.json().get("value", [])
        print(path.split("/")[-1], [(a["principal"]["type"], a["role"]) for a in v] if "roleA" in path else json.dumps(v)[:900])
    except Exception as e:
        print(path.split("/")[-1], str(e)[:500])
