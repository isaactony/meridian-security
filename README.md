# Meridian Retail: who can see what in Microsoft Fabric

The same sales tables in a SQL database, a Warehouse and a Lakehouse, with the same row, column and masking rules on each, and then the other ways to read that data. All of it is tested with one ordinary account, without admin rights in Microsoft Entra. Meridian Retail Co is made up, and so are the customers.

![The three items, the rules on them and who reads through which path](images/architecture.png)

## Who should see what

| Role | Sales rows | Cost of goods | Customer email and phone |
| --- | --- | --- | --- |
| `north_manager` | the North region | no | masked |
| `analyst` | all regions | no | masked |
| `finance` | all regions | yes | yes |
| no role, workspace Admin included | none | none | none |

The rules are in [`sql/rules.sql`](sql/rules.sql). It is one script, and it runs unchanged on the SQL database, the Warehouse and the SQL analytics endpoint of the Lakehouse.

## How one account can test this

Fabric refuses `CREATE USER ... WITHOUT LOGIN` and `CREATE APPLICATION ROLE` in all three, and `EXECUTE AS` in the Warehouse and the SQL analytics endpoint, so there was no made-up user to test with. `CREATE ROLE` works everywhere, and a role that is denied something also denies it to a workspace Admin. The tests put the account that runs the notebook in one role after another, ask the same questions, and take it out again.

## Results

The same answers came back from all three SQL engines.

| Role | Rows | Net sales | Cost | One email |
| --- | --- | --- | --- | --- |
| no role | 0 | none | none | no row |
| `north_manager` | 4,731 | 1,339,120.10 | refused | `nXXX@XXXX.com` |
| `analyst` | 38,042 | 10,639,994.07 | refused | `nXXX@XXXX.com` |
| `finance` | 38,042 | 10,639,994.07 | 6,998,070.49 | in full |

![The roles played in the three engines](images/roles_in_sql.png)

The other paths to the same data, all taken with the same account.

| Path | What came back |
| --- | --- |
| Spark on the files in OneLake, as `north_manager` and workspace Admin | every row, the cost and the emails, for all three items |
| Warehouse query on `sqldb_orders.dbo.sales`, the mirrored copy of the SQL database | all 38,042 rows, because the rules are not mirrored |
| Warehouse query on `lh_sales.dbo.sales` | 0 rows, because the Lakehouse has its own roles |
| `CREATE TABLE AS SELECT` | a copy with only the rows the role may see, reported as a success |
| `WHERE` on a masked email, as `analyst` | the full address after 451 yes or no questions |
| `sm_sales_onelake`, a Direct Lake model on OneLake | follows the roles in the model, not the SQL rules |
| `sm_sales_warehouse`, a Direct Lake model on the Warehouse | falls back to DirectQuery and follows the Warehouse |

## What this does not prove

- With one account there was no workspace Viewer to test. According to the documentation Viewers can't read the files in OneLake by default, so the Spark result is about Admins, Members and Contributors.
- The OneLake security role `NorthManager` is set up on `lh_sales` in the portal, with row and column rules, but it doesn't apply to an Admin and has no members. It has not been tested.
- Sensitivity labels need a Fabric admin to switch them on and labels published in Microsoft Purview. The option doesn't appear in the item settings of this tenant.
- The first version of `sm_sales_warehouse` showed all rows to every role until it was refreshed again. It didn't happen in later attempts and the cause is unknown.

## What is in here

| Path | What it does |
| --- | --- |
| `sql/rules.sql` | roles, row policy, denied column and masks |
| `sql/tables.sql` | the tables of the Warehouse and the SQL database |
| `lab/personas.py` | plays each role with the current account and always leaves it again |
| `lab/other_ways.py` | Spark, the item next door, a copy, and guessing a masked address |
| `lab/model.py` | the two semantic models and the questions asked in DAX |
| `lab/load.py` | loads the three items and compares the row counts with the csv files |
| `notebooks/security_lab.py` | the notebook cells that run it all |
| `data/` | the generated csv files and the script that made them |
| `deploy/deploy.py` | creates the workspace, the three items and the notebook |

## Run it

In any Fabric notebook on a capacity:

```python
import requests
exec(requests.get("https://raw.githubusercontent.com/isaactony/meridian-security/main/deploy/deploy.py").text)
deploy_notebook(deploy())
```

Open `nb_security_lab` in the new workspace and choose Run all. It takes about five minutes. If the mirrored copy of the SQL database is refused with a message about the delta log folder, wait a few minutes and run that cell again. The `NorthManager` role is made by hand, under Manage OneLake security in the Lakehouse.

The tests run without Fabric:

```bash
pip install -r requirements-dev.txt
pytest
```
