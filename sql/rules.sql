-- The same rules for the warehouse, the SQL analytics endpoint and the SQL database.
-- Statements are separated by a line with GO on it. The script can be run again.

DROP SECURITY POLICY IF EXISTS security.region_policy;
GO
DROP FUNCTION IF EXISTS security.can_see_region;
GO
IF SCHEMA_ID('security') IS NULL EXEC('CREATE SCHEMA security');
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'north_manager') CREATE ROLE north_manager;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'analyst') CREATE ROLE analyst;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'finance') CREATE ROLE finance;
GO
-- Rows. A region is visible only to members of a role that is allowed it here.
CREATE FUNCTION security.can_see_region(@region varchar(20))
RETURNS TABLE
WITH SCHEMABINDING
AS RETURN
    SELECT 1 AS allowed
    WHERE (@region = 'North' AND IS_ROLEMEMBER('north_manager') = 1)
       OR IS_ROLEMEMBER('analyst') = 1
       OR IS_ROLEMEMBER('finance') = 1;
GO
CREATE SECURITY POLICY security.region_policy
    ADD FILTER PREDICATE security.can_see_region(region) ON dbo.sales,
    ADD FILTER PREDICATE security.can_see_region(region) ON dbo.customers
    WITH (STATE = ON);
GO
-- Columns. Only finance may read what the goods cost.
DENY SELECT ON dbo.sales (cost_amount) TO north_manager;
GO
DENY SELECT ON dbo.sales (cost_amount) TO analyst;
GO
-- Masks. Contact details are hidden from everyone who does not hold UNMASK.
ALTER TABLE dbo.customers ALTER COLUMN email ADD MASKED WITH (FUNCTION = 'email()');
GO
ALTER TABLE dbo.customers ALTER COLUMN phone ADD MASKED WITH (FUNCTION = 'partial(0, "xxxxx xxx", 3)');
GO
-- Workspace admins, members and contributors hold UNMASK already, so it has to be taken away.
DENY UNMASK TO north_manager;
GO
DENY UNMASK TO analyst;
GO
