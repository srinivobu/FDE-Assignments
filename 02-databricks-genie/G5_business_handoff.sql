-- Databricks notebook source
-- MAGIC %md
-- MAGIC # G5 | Which market needs attention?
-- MAGIC **Sales lead:** "Show me how markets are performing."
-- MAGIC
-- MAGIC **Decision:** Which regional lead should investigate a revenue decline, and
-- MAGIC should they start with order volume or average order value?
-- MAGIC
-- MAGIC **0-5 minutes:** Record the start time and confirm these assumptions with the lead.
-- MAGIC
-- MAGIC | Scope decision | Reason |
-- MAGIC |---|---|
-- MAGIC | Market means fulfillment region (NA or EU), not customer location. | This matches the G1 orders field and avoids a customer join. |
-- MAGIC | Compare November 2026 with October 2026 by order date. | Two complete sample months avoid a partial-month comparison. |
-- MAGIC | Count only delivered orders, in USD before tax and shipping. | This follows G2's revenue rule; cancellations would distort the comparison. |
-- MAGIC | Show revenue, order count and average order value (AOV). | These separate volume changes from changes in spend per order. |
-- MAGIC | Exclude margin, pricing and product mix. | The sample has no cost or item data to support those conclusions. |
-- MAGIC
-- MAGIC **5-15 minutes:** Run the setup on a Unity Catalog SQL warehouse. Replace
-- MAGIC `gold` throughout with a writable training catalog if needed. All data is synthetic.

-- COMMAND ----------

CREATE SCHEMA IF NOT EXISTS gold.g5_market_demo;

-- COMMAND ----------

CREATE TABLE IF NOT EXISTS gold.g5_market_demo.orders
USING DELTA
COMMENT 'Synthetic market demo: one row per order, amounts in USD before tax and shipping.'
AS SELECT * FROM VALUES
  (1, DATE '2026-10-04', 'NA', 'delivered', 150.00),
  (2, DATE '2026-10-18', 'NA', 'delivered', 150.00),
  (3, DATE '2026-10-09', 'EU', 'delivered', 200.00),
  (4, DATE '2026-10-21', 'EU', 'delivered', 200.00),
  (5, DATE '2026-11-02', 'NA', 'delivered', 150.00),
  (6, DATE '2026-11-10', 'NA', 'delivered', 150.00),
  (7, DATE '2026-11-27', 'NA', 'delivered', 150.00),
  (8, DATE '2026-11-06', 'EU', 'delivered', 140.00),
  (9, DATE '2026-11-19', 'EU', 'delivered', 160.00),
  (10, DATE '2026-11-25', 'EU', 'cancelled', 250.00)
AS sample_orders(order_id, order_date, region, order_status, order_amount);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC **15-30 minutes:** Create a Genie space named **G5 - Market Performance**.
-- MAGIC Select the warehouse, add only `gold.g5_market_demo.orders`, and save these general instructions:
-- MAGIC
-- MAGIC > Market means region. For market performance, compare November 2026 with
-- MAGIC > October 2026 by order_date unless another period is specified. For each region,
-- MAGIC > filter to order_status = 'delivered' for all three metrics: revenue = SUM(order_amount),
-- MAGIC > orders = COUNT(*), AOV = AVG(order_amount). Show both months, USD amounts and
-- MAGIC > percentage revenue change = 100 * (November - October) / NULLIF(October, 0)
-- MAGIC > for the default comparison. Flag declines. Do not infer causes beyond these metrics.
-- MAGIC
-- MAGIC **30-45 minutes:** Ask these in one conversation. Save the answers and SQL.
-- MAGIC
-- MAGIC 1. Show me how markets are performing.
-- MAGIC 2. Which market declined? Was it fewer orders or smaller orders?
-- MAGIC 3. Show the delivered order IDs and amounts for that market in November.
-- MAGIC
-- MAGIC Compare the answers to the reference query below. If EU shows $550 for November,
-- MAGIC check whether the generated SQL counted cancelled order 10.

-- COMMAND ----------

WITH monthly AS (
  SELECT region, trunc(order_date, 'MM') AS order_month,
         SUM(order_amount) AS revenue_usd, COUNT(*) AS orders,
         ROUND(AVG(order_amount), 2) AS aov_usd
  FROM gold.g5_market_demo.orders
  WHERE order_status = 'delivered'
    AND order_date >= DATE '2026-10-01' AND order_date < DATE '2026-12-01'
  GROUP BY region, trunc(order_date, 'MM')
), comparison AS (
  SELECT *, LAG(revenue_usd) OVER (PARTITION BY region ORDER BY order_month) AS prior_usd
  FROM monthly
)
SELECT region, order_month, revenue_usd, orders, aov_usd,
       ROUND(100 * (revenue_usd - prior_usd) / NULLIF(prior_usd, 0), 1) AS change_pct
FROM comparison
ORDER BY region, order_month;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC **45-50 minutes | Handoff to the sales lead**
-- MAGIC
-- MAGIC Expected sample takeaway: **Review EU first.** Revenue fell 25% ($400 to $300).
-- MAGIC Two orders were delivered in each month, but average spend fell from $200 to
-- MAGIC $150. November orders 8 and 9 were $140 and $160. Ask the EU lead to review
-- MAGIC discounts and product mix before recommending a response. NA grew 50% ($300 to
-- MAGIC $450) from one additional order at an unchanged $150 average.
-- MAGIC
-- MAGIC Share the space with the authorized reviewer using Can Run and confirm they
-- MAGIC can read the sample table. Send the space link and the first prompt.
-- MAGIC
-- MAGIC **Submission:** Record actual start, finish and elapsed minutes (target under 60),
-- MAGIC space link, screenshots of the conversation and SQL, and any differences from
-- MAGIC the sample takeaway. Record whether the stakeholder accepted the market definition.
