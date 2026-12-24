-- Tables for the warehouse and the SQL database. The lakehouse gets the same three from Spark.
DROP SECURITY POLICY IF EXISTS security.region_policy;
GO
DROP TABLE IF EXISTS dbo.sales;
GO
DROP TABLE IF EXISTS dbo.customers;
GO
DROP TABLE IF EXISTS dbo.stores;
GO
CREATE TABLE dbo.stores (store_id varchar(10) NOT NULL, store_name varchar(60) NOT NULL, region varchar(20) NOT NULL);
GO
CREATE TABLE dbo.customers (customer_id varchar(10) NOT NULL, full_name varchar(80) NOT NULL, email varchar(120) NOT NULL,
    phone varchar(20) NOT NULL, region varchar(20) NOT NULL);
GO
CREATE TABLE dbo.sales (order_id varchar(12) NOT NULL, line_number int NOT NULL, order_date date NOT NULL,
    store_id varchar(10) NOT NULL, region varchar(20) NOT NULL, customer_id varchar(10) NOT NULL, product_id varchar(10) NOT NULL,
    quantity int NOT NULL, net_sales decimal(12, 2) NOT NULL, cost_amount decimal(12, 2) NOT NULL);
GO
