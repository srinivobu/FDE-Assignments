-- Databricks notebook source
-- MAGIC %md
-- MAGIC # G2: When does an order count as revenue?
-- MAGIC For this exercise, Finance recognizes revenue only on delivered orders.
-- MAGIC Sales tracks gross order value across every status. Both use the same USD
-- MAGIC amount before tax and shipping, but they count different orders.
-- MAGIC
-- MAGIC Import this SQL notebook into Databricks. Run the setup once on a Unity Catalog
-- MAGIC SQL warehouse. Substitute a writable training catalog for `gold` if needed.
-- MAGIC This synthetic subset of G1 uses a separate schema and does not change G1.

-- COMMAND ----------

CREATE SCHEMA IF NOT EXISTS gold.g2_order_fulfillment;

-- COMMAND ----------

CREATE TABLE gold.g2_order_fulfillment.orders
USING DELTA
COMMENT 'One row per order. Order amounts are in USD before tax and shipping.'
AS SELECT * FROM VALUES
  (101, 'delivered', 100.00),
  (102, 'delivered', 150.00),
  (103, 'cancelled',  80.00),
  (104, 'returned',  120.00),
  (105, 'shipped',   200.00)
AS sample_orders(order_id, order_status, order_amount);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Reproduce the ambiguity
-- MAGIC Create a Genie space named **G2 - Order Fulfillment** with only the new
-- MAGIC orders table. Leave instructions and example queries empty.
-- MAGIC In a new conversation, ask exactly: **What was our revenue?**
-- MAGIC Save the response and generated SQL before editing anything.
-- MAGIC
-- MAGIC If Genie already uses delivered orders or asks for clarification, record that.
-- MAGIC To reproduce the failure deliberately, add this legacy instruction in the
-- MAGIC exercise space only: *Revenue is the sum of order_amount across all statuses.*
-- MAGIC Save, repeat the original question in a new conversation, and label this
-- MAGIC attempt a controlled failure rather than an unprompted error.

-- COMMAND ----------

SELECT order_status, COUNT(*) AS orders, SUM(order_amount) AS amount_usd
FROM gold.g2_order_fulfillment.orders
GROUP BY order_status
ORDER BY order_status;

-- COMMAND ----------

SELECT SUM(order_amount) AS gross_order_value_usd,
       SUM(CASE WHEN order_status = 'delivered' THEN order_amount ELSE 0 END) AS revenue_usd
FROM gold.g2_order_fulfillment.orders;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Diagnose the generated SQL
-- MAGIC An unfiltered sum returns **$650**. It includes $80 cancelled, $120 returned
-- MAGIC and $200 shipped but not delivered. That overstates Finance revenue by **$400**.
-- MAGIC Excluding cancellations alone still returns $570. Compare the actual predicate
-- MAGIC with these status totals before attributing the error to a missing filter.
-- MAGIC The amount column describes the units, not when Finance recognizes revenue.
-- MAGIC
-- MAGIC ## 3. Fix the space, not the prompt
-- MAGIC Replace any legacy rule with this text in the space's general instructions:
-- MAGIC
-- MAGIC > For revenue or recognized revenue, sum order_amount once per order only
-- MAGIC > where order_status = 'delivered'. For gross order value, sum order_amount
-- MAGIC > across all statuses. Report USD before tax and shipping. These metrics
-- MAGIC > use the same order_amount column but have different status rules.
-- MAGIC
-- MAGIC In the space's data settings, set the `order_amount` column description to:
-- MAGIC
-- MAGIC > USD before tax and shipping, recorded even for cancelled and returned
-- MAGIC > orders. Summing this column without a status filter gives gross order
-- MAGIC > value. Only delivered orders contribute to recognized revenue.
-- MAGIC
-- MAGIC Save. Keep the same space, user and data. In a fresh conversation ask exactly:
-- MAGIC **What was our revenue?** Compare the generated SQL with this reference:

-- COMMAND ----------

SELECT SUM(order_amount) AS revenue_usd
FROM gold.g2_order_fulfillment.orders
WHERE order_status = 'delivered';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 4. Submission evidence
-- MAGIC Ask **What was our gross order value?** separately to make sure the rule
-- MAGIC did not restrict every metric to delivered orders.
-- MAGIC
-- MAGIC | Run | Expected interpretation | Actual answer | Generated SQL or screenshot |
-- MAGIC |---|---|---|---|
-- MAGIC | Original | Record Genie's interpretation | Pending | Pending |
-- MAGIC | Controlled failure, if needed | All statuses: $650 | Pending or N/A | Pending or N/A |
-- MAGIC | After fix | Delivered only: $250 | Pending | Pending |
-- MAGIC | Gross order value | All statuses: $650 | Pending | Pending |
-- MAGIC
-- MAGIC Record the space ID and the incorrect SQL predicate (or missing predicate).
-- MAGIC Attach the instruction change and both conversation results. Mark G2 complete
-- MAGIC only when the original question demonstrates a failure followed by the correct
-- MAGIC answer and the gross order value remains unchanged.
