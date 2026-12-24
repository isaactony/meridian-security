"""Creates the items and loads the data. REF is the commit the notebook was started with."""
import sempy.fabric as fabric

client = fabric.FabricRestClient()
ids = deploy()
SERVERS, ENDPOINT = servers(client, ids)
load_lakehouse(spark, client, ids, ENDPOINT, REF)
load_warehouse(connect(*SERVERS["Warehouse"]), REF)
load_database(connect(*SERVERS["SQL database"]), REF)
