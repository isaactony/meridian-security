"""Checks the parts that don't need Fabric."""
import base64
import csv
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "lab"), str(ROOT / "deploy")]
import connect  # noqa: E402
import deploy  # noqa: E402
import load  # noqa: E402
import model  # noqa: E402
import other_ways  # noqa: E402
import personas  # noqa: E402

RULES = (ROOT / "sql/rules.sql").read_text()
for name in ("attempt", "reason", "run_script"):
    setattr(personas, name, getattr(connect, name))
for name in ("become", "leave_all", "answer_text"):
    setattr(other_ways, name, getattr(personas, name))
other_ways.attempt = connect.attempt


class FakeServer:
    """Remembers role membership and answers just enough SQL for the role code."""

    def __init__(self, address=None):
        self.member, self.log, self.address, self.description = set(), [], address, True

    def cursor(self):
        return self

    def execute(self, sql):
        self.log.append(sql)
        self.answer = [("x",)]
        if m := re.match(r"ALTER ROLE (\w+) (ADD|DROP) MEMBER", sql):
            (self.member.add if m[2] == "ADD" else self.member.discard)(m[1])
            self.description = None
            return
        self.description = True
        if m := re.match(r"SELECT IS_ROLEMEMBER\('(\w+)'\)", sql):
            self.answer = [(int(m[1] in self.member),)]
        elif "NAME()" in sql:
            self.answer = [("someone@meridian.example",)]
        elif "boom" in sql:
            raise RuntimeError("[42000] [Driver][SQL Server]The SELECT permission was denied on the column 'cost_amount'. (230) (SQL)")
        elif m := re.search(r"LEFT\(email, (\d+)\) = '(.*)'$", sql):
            self.answer = [(int(self.address[:int(m[1])] == m[2]),)]

    def fetchall(self):
        return self.answer


def test_script_is_split_on_go_and_comments_are_dropped():
    assert connect.batches("-- note\nA\nGO\nB -- kept\nC\nGO\n") == ["A", "B -- kept\nC"]
    assert len(connect.batches(RULES)) == RULES.count("\nGO\n")


def test_reason_is_the_servers_own_sentence():
    assert connect.reason("REFUSED [42000] [Microsoft][SQL Server]EXECUTE AS is not supported. (15868) (SQLExecDirectW)") == \
        "refused: EXECUTE AS is not supported."


def test_each_role_is_played_alone_and_left_at_the_end():
    server = FakeServer()
    seen = []
    personas.ask, original = (lambda cn: seen.append(set(cn.member)) or {}), personas.ask
    try:
        personas.play(server)
    finally:
        personas.ask = original
    assert seen == [set(), {"north_manager"}, {"analyst"}, {"finance"}]
    assert server.member == set()


def test_roles_are_left_even_when_a_question_breaks():
    server = FakeServer()
    personas.ask, original = (lambda cn: 1 / 0), personas.ask
    try:
        with pytest.raises(ZeroDivisionError):
            personas.play(server, roles=("finance",))
    finally:
        personas.ask = original
    assert server.member == set()


def test_a_denied_column_reads_as_refused():
    assert personas.answer_text(connect.attempt(FakeServer(), "boom")) == "refused"


def test_masked_address_is_found_from_counts_alone():
    server = FakeServer("mia.hall@example.com")
    assert other_ways.guess_masked_email(server, "C1")["worked out"] == "mia.hall@example.com"
    assert server.member == set()


def test_a_load_that_copied_nothing_is_an_error(monkeypatch):
    monkeypatch.setattr(load, "fetch", lambda path, ref: (ROOT / path).read_text())
    sizes = {t: len((ROOT / f"data/{t}.csv").read_text().splitlines()) - 1 for t in load.TABLES}
    monkeypatch.setattr(load, "attempt", lambda cn, sql: [(sizes[sql.split("dbo.")[1]],)], raising=False)
    load.check_counts(None, "main")
    sizes["sales"] = 0
    with pytest.raises(RuntimeError, match="sales: 0 rows loaded, the file has 38042"):
        load.check_counts(None, "main")


def test_every_restricted_role_loses_the_cost_and_the_unmasked_details():
    for role in ("north_manager", "analyst"):
        assert f"DENY SELECT ON dbo.sales (cost_amount) TO {role}" in RULES
        assert f"DENY UNMASK TO {role}" in RULES
    assert "TO finance" not in RULES


def test_model_roles_and_sources():
    def bim(body):
        return json.loads(base64.b64decode(body["parts"][0]["payload"]))["model"]
    lake, sql = bim(model.definition("onelake", "https://x/ws/lh", True)), bim(model.definition("sql", ("srv", "wh"), False))
    assert [r["name"] for r in lake["roles"]] == ["North manager", "Regional manager"] and "roles" not in sql
    assert 'Sql.Database("srv", "wh")' in sql["expressions"][0]["expression"]
    assert "region_access" not in [t["name"] for t in sql["tables"]]
    columns = {t["name"]: {c["name"] for c in t["columns"]} for t in lake["tables"]}
    for role in lake["roles"]:
        for t in role["tablePermissions"]:
            assert {c["name"] for c in t.get("columnPermissions", [])} <= columns[t["name"]]


def test_model_answers_are_short(monkeypatch):
    answers = {"rows and net sales": [["<NA>", float("nan")]], "regions": [["East"], ["South"], ["South"]], "cost": "refused: long text", "an email": []}
    by_dax = {dax: answers[q] for q, dax in model.DAX.items()}
    monkeypatch.setattr(model, "ask_model", lambda fabric, ws, m, dax, **who: by_dax[dax])
    assert list(model.ask_as(None, None, None, "x").values()) == ["x", "nothing", "East, South", "refused", "nothing"]


def test_notebook_gets_the_commit_in_its_first_cell():
    cells = deploy.notebook((ROOT / "notebooks/security_lab.py").read_text(), "abc1234")["cells"]
    assert 'REF = "abc1234"' in "".join(cells[0]["source"])
    for c in cells:
        compile("".join(c["source"]), "cell", "exec")


def test_data_is_clean_and_made_up():
    def rows(name):
        with open(ROOT / "data" / name) as f:
            return list(csv.DictReader(f))
    customers, sales, stores = rows("customers.csv"), rows("sales.csv"), {s["store_id"]: s["region"] for s in rows("stores.csv")}
    ids = {c["customer_id"] for c in customers}
    assert len(ids) == len(customers) and all(c["email"].endswith("@example.com") for c in customers)
    assert all(re.fullmatch(r"07700 900\d{3}", c["phone"]) for c in customers)
    assert len({(s["order_id"], s["line_number"]) for s in sales}) == len(sales) == 38042
    assert all(s["customer_id"] in ids and stores[s["store_id"]] == s["region"] for s in sales)
    assert sum(s["region"] == "North" for s in sales) == 4731
