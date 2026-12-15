# G1: Genie Space Sample Instructions (Trusted Queries)

## Overview
These are the 3 sample instructions that teach Genie business logic. Users will phrase questions differently, but Genie will recognize the intent and use the template SQL.

---

## Instruction 1: On-Time Delivery Metric

### User Might Ask
- "What percentage of orders were delivered on time?"
- "What's our on-time delivery rate?"
- "How many orders arrived by their promised date?"
- "Show me on-time performance for December"

### Why This Needs an Instruction
**Ambiguity risk**: Users might confuse:
- When did we SHIP? (fulfillment_date)
- When did customer RECEIVE? (actual_delivery_date)
- Did it arrive on time? (actual_delivery_date vs expected_delivery_date)

**Without instruction**: Genie might pick wrong date columns → wrong answer

### Trusted Query (Genie learns this)
```sql
-- Template: On-time delivery rate
SELECT 
  COUNT(DISTINCT fi.fulfillment_id) as total_deliveries,
  SUM(CASE WHEN fi.actual_delivery_date <= fi.expected_delivery_date THEN 1 ELSE 0 END) as on_time_count,
  CAST(SUM(CASE WHEN fi.actual_delivery_date <= fi.expected_delivery_date THEN 1 ELSE 0 END) AS FLOAT) 
    / COUNT(DISTINCT fi.fulfillment_id) * 100 as on_time_pct
FROM gold.order_fulfillment.fulfillment_items fi
WHERE fi.actual_delivery_date IS NOT NULL
  AND fi.fulfillment_status = 'delivered'
  -- Time range filter would be inserted here
```

### Business Rule Encoded
- **Definition**: On-time = `actual_delivery_date <= expected_delivery_date`
- **Data quality**: Only count items with `actual_delivery_date` (not in-transit)
- **Status filter**: Only count `fulfillment_status = 'delivered'` (not cancelled/returned)

### Expected Genie Behavior
```
User: "What was our on-time delivery rate in November?"
Genie: [Recognizes "on-time delivery rate" query pattern]
       [Loads Instruction 1 template]
       [Adds time filter: WHERE ... AND MONTH(actual_delivery_date) = 11]
       [Generates correct SQL]
       [Returns: "92.3% of deliveries arrived on time"]
```

---

## Instruction 2: Active Customers

### User Might Ask
- "How many active customers do we have?"
- "What's our active customer base?"
- "Who are our active customers in the premium segment?"
- "How many customers ordered this month?"

### Why This Needs an Instruction
**Ambiguity risk**: "Active" could mean:
- Definition A: Account active status (is_active column)
- Definition B: Ordered recently (past 90 days)
- Definition C: Ordered ever (all-time)
- Definition D: High spenders (LTV > threshold)

**Without instruction**: Genie might pick any definition → inconsistent answers

### Trusted Query (Genie learns this)
```sql
-- Template: Active customer count
SELECT 
  COUNT(DISTINCT c.customer_id) as active_customer_count,
  COUNT(DISTINCT c.customer_id) FILTER (WHERE c.customer_segment = 'premium') as active_premium_customers,
  COUNT(DISTINCT c.customer_id) FILTER (WHERE c.customer_segment = 'vip') as active_vip_customers
FROM gold.order_fulfillment.customers c
WHERE c.is_active = TRUE
  -- Optional: AND c.customer_id IN (
  --   SELECT DISTINCT customer_id FROM gold.order_fulfillment.orders
  --   WHERE order_date >= DATE_SUB(CURRENT_DATE(), 180)
  -- )
```

### Business Rule Encoded
- **Definition**: Active = `is_active = TRUE` (column is updated daily based on 180-day purchase history)
- **Company standard**: "Active" is a pre-computed flag, not calculated per-query
- **Segment breakdown**: Can optionally break down by customer_segment

### Expected Genie Behavior
```
User: "How many VIP customers are active?"
Genie: [Recognizes "active customers" pattern]
       [Loads Instruction 2 template]
       [Knows to filter by customer_segment = 'vip']
       [Generates SQL with segment filter]
       [Returns: "2,347 active VIP customers"]
```

---

## Instruction 3: Fulfillment Speed by Product

### User Might Ask
- "Which products take longest to ship?"
- "What's our average fulfillment time by category?"
- "Show me fulfillment performance for electronics vs clothing"
- "How long does it take to fulfill a [product name]?"

### Why This Needs an Instruction
**Ambiguity risk**: "Fulfillment speed" could mean:
- How fast do we PROMISE? (fulfillment_sla_days on products)
- How fast do we ACTUALLY ship? (order_date to fulfillment_date)
- How fast does it arrive? (fulfillment_date to actual_delivery_date)
- Are we meeting our SLA? (actual vs promised)

**Without instruction**: Genie might mix these up → wrong analysis

### Trusted Query (Genie learns this)
```sql
-- Template: Fulfillment speed by product/category
SELECT 
  p.product_name,
  p.category,
  p.subcategory,
  p.fulfillment_sla_days as promised_sla_days,
  COUNT(DISTINCT fi.fulfillment_id) as items_shipped,
  CAST(AVG(DATEDIFF(fi.fulfillment_date, o.order_date)) AS DECIMAL(10,1)) as avg_days_to_ship,
  PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY DATEDIFF(fi.fulfillment_date, o.order_date)) as median_days_to_ship,
  MAX(DATEDIFF(fi.fulfillment_date, o.order_date)) as max_days_to_ship,
  CAST(SUM(CASE WHEN DATEDIFF(fi.fulfillment_date, o.order_date) <= p.fulfillment_sla_days THEN 1 ELSE 0 END) AS FLOAT)
    / COUNT(*) * 100 as sla_compliance_pct
FROM gold.order_fulfillment.fulfillment_items fi
JOIN gold.order_fulfillment.orders o ON fi.order_id = o.order_id
JOIN gold.order_fulfillment.products p ON fi.product_id = p.product_id
WHERE fi.fulfillment_status = 'shipped'
  AND o.order_date >= DATE_SUB(CURRENT_DATE(), 90)  -- Optional: last 90 days
GROUP BY p.product_id, p.product_name, p.category, p.subcategory, p.fulfillment_sla_days
ORDER BY avg_days_to_ship DESC
```

### Business Rule Encoded
- **What we measure**: Order placed → Item shipped (not delivery)
- **Comparison**: Actual fulfillment time vs promised SLA
- **SLA compliance**: Calculate % of items shipped within SLA
- **Grouping**: By product AND category (allows both granular and summary views)
- **Time window**: Can filter to recent period or all-time

### Expected Genie Behavior
```
User: "Which categories are slowest to fulfill?"
Genie: [Recognizes "fulfillment speed" pattern]
       [Loads Instruction 3 template]
       [Groups by category instead of product]
       [Generates SQL with category aggregation]
       [Returns: "Electronics avg 6.2 days (vs 5-day SLA); Clothing avg 2.3 days (vs 2-day SLA)"]
```

---

## Summary: 3 Instructions That Teach Genie

| # | Instruction | Business Term | Key Column | Purpose |
|---|---|---|---|---|
| **1** | On-time delivery | "On time?" | actual_delivery_date vs expected_delivery_date | Quality metric |
| **2** | Active customers | "Active" | is_active + 180-day history | Customer base |
| **3** | Fulfillment speed | "How fast to ship?" | DATEDIFF(fulfillment_date, order_date) | Performance benchmark |

---

## How Genie Uses Instructions

1. **User asks natural language question**
   ```
   "What percentage of electronics were on-time last month?"
   ```

2. **Genie NLU recognizes intent**
   - Keywords: "percentage", "on-time", "electronics"
   - Matches: Instruction 1 (on-time delivery) + category filter

3. **Genie looks up instruction template**
   - Load: Instruction 1 (on-time query)
   - Load: Product category logic
   - Load: Date range filter (last month)

4. **Genie generates SQL**
   ```sql
   SELECT 
     p.category,
     CAST(SUM(CASE WHEN fi.actual_delivery_date <= fi.expected_delivery_date THEN 1 ELSE 0 END) AS FLOAT)
       / COUNT(*) * 100 as on_time_pct
   FROM fulfillment_items fi
   JOIN products p ON fi.product_id = p.product_id
   WHERE p.category = 'electronics'
     AND MONTH(fi.actual_delivery_date) = {current_month-1}
   ```

5. **Genie runs query and returns answer**
   - Result: "95.2% of electronics were on-time last month"

---

## Success Criteria for Instruction Quality

✅ **Clear and unambiguous**: "On-time" means specific date comparison  
✅ **Generalizable**: Other questions can reuse the template  
✅ **Teachable**: Genie learns the business logic once  
✅ **Verifiable**: Result can be validated against business understanding  
✅ **Documented**: Stored with clear comments in Genie Space  

**Result**: Users ask in natural language, Genie generates correct SQL every time
