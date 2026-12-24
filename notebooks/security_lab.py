"""The cells of the lab notebook. deploy.py turns every block into a cell and fills in the commit."""
# %%
# Load the project's functions from GitHub
import pandas as pd
import requests
import sempy.fabric as fabric

REF = "COMMIT"
exec(requests.get(f"https://raw.githubusercontent.com/isaactony/meridian-security/{REF}/lab/run.py").text)
go("deploy/deploy", "lab/connect", "lab/load", "lab/check_support", "lab/personas", "lab/other_ways", "lab/refresh", "lab/model",
   ref=REF, scope=globals())
client = fabric.FabricRestClient()
ids = deploy()
WS = ids["workspace"]
SERVERS, ENDPOINT = servers(client, ids)
pd.set_option("display.max_colwidth", 90, "display.width", 250)
# %%
# Load the same three tables everywhere. This takes about two minutes and is needed once.
load_lakehouse(spark, client, ids, ENDPOINT, REF)
load_warehouse(connect(*SERVERS["Warehouse"]), connect(*SERVERS["SQL endpoint"]), REF)
load_database(connect(*SERVERS["SQL database"]), REF)
# %%
# Can I pretend to be somebody else?
pd.DataFrame(check_support(SERVERS), columns=["engine", "statement", "answer"])
# %%
# The same rules in three engines, asked with my own account in one role after another
pd.DataFrame(rules_everywhere(SERVERS, fetch("sql/rules.sql", REF)))
# %%
# The same tables while I am the North manager, first through SQL and then from the files in OneLake
pd.DataFrame(sql_and_spark(spark, SERVERS, ids))
# %%
# The North manager of the warehouse asks for the tables of the items next door
pd.DataFrame([from_next_door(SERVERS)])
# %%
# How many rows does a copy of the sales table get?
pd.DataFrame([copy_table(connect(*SERVERS["Warehouse"]), role) for role in (None, "north_manager", "finance")])
# %%
# What an analyst can find out about a masked address
pd.DataFrame([guess_masked_email(connect(*SERVERS["Warehouse"]), "C00001")])
# %%
# Create the two semantic models
folder = f"https://onelake.dfs.fabric.microsoft.com/{WS}/{ids['lh_sales']}"
ensure_model(client, WS, "sm_sales_onelake", definition("onelake", folder, roles=True))
ensure_model(client, WS, "sm_sales_warehouse", definition("sql", SERVERS["Warehouse"], roles=False))
[(m, *refresh(fabric, WS, m)) for m in ("sm_sales_onelake", "sm_sales_warehouse")]
# %%
# The roles inside the semantic model
pd.DataFrame([ask_as(fabric, WS, "sm_sales_onelake", "myself"),
              ask_as(fabric, WS, "sm_sales_onelake", "North manager", role="North manager"),
              *dynamic_role(fabric, spark, ids)])
# %%
# The model that goes through the warehouse, while I play the warehouse roles
pd.DataFrame(warehouse_model(fabric, SERVERS, WS))
