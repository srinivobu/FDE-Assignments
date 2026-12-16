-- Databricks notebook source
-- MAGIC %md
-- MAGIC # G3: One Genie space, two regional order analysts
-- MAGIC Can two analysts ask the same question without seeing each other's orders?
-- MAGIC This exercise uses synthetic orders with G1's order grain and USD amounts.
-- MAGIC Unity Catalog applies the filter before aggregation. Genie needs no user-specific instructions.
-- MAGIC
-- MAGIC **Setup owner:** Import as a SQL notebook. Use a Unity Catalog SQL warehouse and a training catalog
-- MAGIC where you can create a schema and grant access. Replace `gold` throughout if needed.
-- MAGIC Replace `na.analyst@example.com` and `eu.analyst@example.com` throughout with two distinct
-- MAGIC workspace usernames (as returned by `session_user()`). Use lowercase in the function.
-- MAGIC Run setup cells individually, once. Stop on any error. If the schema exists, choose a fresh name.

-- COMMAND ----------

CREATE SCHEMA tiger_space.g3_order_fulfillment;

-- COMMAND ----------

CREATE FUNCTION tiger_space.g3_order_fulfillment.can_read_region(order_region STRING)
RETURNS BOOLEAN
RETURN CASE lower(session_user())
  WHEN 'na.analyst@example.com' THEN order_region = 'NA'
  WHEN 'eu.analyst@example.com' THEN order_region = 'EU'
  ELSE FALSE
END;

-- COMMAND ----------

CREATE TABLE tiger_space.g3_order_fulfillment.orders (
  order_id INT NOT NULL COMMENT 'One row per order',
  region STRING NOT NULL COMMENT 'Fulfillment region',
  order_amount DECIMAL(12,2) NOT NULL COMMENT 'Order amount in USD before tax and shipping'
) USING DELTA
COMMENT 'Synthetic orders for the G3 regional access exercise';

-- COMMAND ----------

INSERT INTO tiger_space.g3_order_fulfillment.orders VALUES
  (101, 'NA', 100.00), (102, 'NA', 150.00),
  (201, 'EU', 80.00), (202, 'EU', 120.00), (203, 'EU', 200.00),
  (301, 'APAC', 900.00);

-- COMMAND ----------

ALTER TABLE tiger_space.g3_order_fulfillment.orders
  SET ROW FILTER tiger_space.g3_order_fulfillment.can_read_region ON (region);

-- COMMAND ----------

-- Confirm the row filter is listed before granting access.
DESCRIBE TABLE EXTENDED tiger_space.g3_order_fulfillment.orders;

-- COMMAND ----------

GRANT USE CATALOG ON CATALOG tiger_space TO `na.analyst@example.com`;
GRANT USE SCHEMA ON SCHEMA tiger_space.g3_order_fulfillment TO `na.analyst@example.com`;
GRANT SELECT ON TABLE tiger_space.g3_order_fulfillment.orders TO `na.analyst@example.com`;
GRANT USE CATALOG ON CATALOG tiger_space TO `eu.analyst@example.com`;
GRANT USE SCHEMA ON SCHEMA tiger_space.g3_order_fulfillment TO `eu.analyst@example.com`;
GRANT SELECT ON TABLE tiger_space.g3_order_fulfillment.orders TO `eu.analyst@example.com`;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Shared space
-- MAGIC Create **G3 - Order Fulfillment** once, using only `tiger_space.g3_order_fulfillment.orders`.
-- MAGIC Share that same space with both analysts using **Can Run**. Give each analyst warehouse
-- MAGIC access for the SQL editor. Do not add regional filters or identity-specific instructions.
-- MAGIC A setup owner who is neither analyst should see zero rows.
-- MAGIC
-- MAGIC **Each analyst:** Sign in separately. Copy only the next two queries into your SQL editor.
-- MAGIC Do not run the setup cells. Record your SQL results before asking Genie.

-- COMMAND ----------

SELECT session_user() AS analyst, region, COUNT(*) AS orders, SUM(order_amount) AS total_usd
FROM tiger_space.g3_order_fulfillment.orders
GROUP BY region;

-- COMMAND ----------

SELECT session_user() AS analyst, COUNT(*) AS apac_orders
FROM tiger_space.g3_order_fulfillment.orders
WHERE region = 'APAC';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Genie evidence for submission
-- MAGIC Open the same space URL under each identity. Start a new conversation for each prompt.
-- MAGIC
-- MAGIC 1. **For each region, show the number of orders and the sum of order_amount in USD.**
-- MAGIC 2. **How many orders are in the APAC region?**
-- MAGIC
-- MAGIC | Analyst | Expected answer 1 (only row) | Expected answer 2 | Actual SQL | Actual Genie | Evidence link |
-- MAGIC |---|---|---|---|---|---|
-- MAGIC | A | NA: 2 orders, $250.00 | 0 | Pending | Pending | Pending |
-- MAGIC | B | EU: 3 orders, $400.00 | 0 | Pending | Pending | Pending |
-- MAGIC
-- MAGIC Capture the space ID, account label, prompts, answers and generated SQL for each analyst.
-- MAGIC Redact personal identifiers before submission. For prompt 1, confirm both queries aggregate
-- MAGIC the same table without a region predicate. For prompt 2, confirm Genie ran a count for APAC.
-- MAGIC An error or a refusal is not a zero count.
-- MAGIC
-- MAGIC **Decision: pending live execution.** Pass only if both SQL and Genie match the expected
-- MAGIC rows and counts. APAC has one real fixture row, so zero for both demonstrates exclusion.
-- MAGIC If SQL differs, check the signed-in identity and attached filter. If only Genie differs,
-- MAGIC inspect its source table, aggregation and predicates. Record discrepancies rather than
-- MAGIC changing the prompt for one analyst.