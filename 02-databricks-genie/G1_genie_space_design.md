# G1: Build Genie Space from Scratch — Order Fulfillment

## Overview

**Objective**: Create a Genie Space for order fulfillment analytics so business users can ask natural language questions without SQL knowledge.

**Domain**: Order fulfillment (order management, fulfillment tracking, delivery performance)

**Scope**: Intentionally curated to 4 tables (don't expose entire catalog)

---

## Genie Space Definition

### Name & Purpose
- **Space name**: `order_fulfillment`
- **Description**: "Analytics for order fulfillment operations. Users can ask about orders, fulfillment status, delivery times, and performance metrics."
- **Governance**: Row-level security enabled; users see only orders for their region/channel

---

## Tables in Genie Space

### 1. orders (Fact Table)
**Purpose**: Core order records  
**Row count**: 2.8M  
**Last updated**: Dec 15, 2026

| Column | Type | Description | Business Definition |
|---|---|---|---|
| order_id | INT | Unique order identifier | Primary key; never null |
| customer_id | INT | Foreign key to customers | Links to customer master |
| order_date | DATE | Date order was placed | Partition column; use for filtering recent orders |
| order_time | TIMESTAMP | Exact timestamp | For time-of-day analysis |
| order_amount | DECIMAL(12,2) | Total order amount in USD | Includes items but excludes tax/shipping |
| tax_amount | DECIMAL(10,2) | Sales tax | Calculated at checkout |
| shipping_cost | DECIMAL(10,2) | Shipping charge | 0 if free shipping applied |
| order_status | STRING | Current order status | Values: pending, confirmed, processing, shipped, delivered, cancelled, returned |
| channel | STRING | Sales channel | Values: web, mobile, retail, wholesale |
| region | STRING | Fulfillment region | Values: NA, EU, APAC, LATAM |
| created_at | TIMESTAMP | Record creation time | UTC timestamp |
| updated_at | TIMESTAMP | Last update time | UTC timestamp |

**Key Insight**: `order_status` is different from `fulfillment_status` (see fulfillment_items table below)

---

### 2. fulfillment_items (Fact Table)
**Purpose**: Line items in fulfillment (tracks individual product fulfillment)  
**Row count**: 8.9M  
**Last updated**: Dec 15, 2026

| Column | Type | Description | Business Definition |
|---|---|---|---|
| fulfillment_id | INT | Unique fulfillment identifier | Primary key |
| order_id | INT | Foreign key to orders | Links to parent order |
| product_id | INT | Foreign key to products | What product was ordered |
| quantity_ordered | INT | Quantity in order | Total units ordered |
| quantity_shipped | INT | Quantity already shipped | Partial shipments are possible |
| quantity_returned | INT | Quantity returned | For return/refund tracking |
| unit_price | DECIMAL(10,2) | Price per unit at order time | Historical price (may differ from current) |
| fulfillment_status | STRING | Line item fulfillment status | Values: pending, allocated, packed, shipped, delivered, returned, cancelled |
| fulfillment_date | DATE | Date item was shipped | Use for delivery SLA tracking |
| fulfillment_time | TIMESTAMP | Exact ship timestamp | For speed metrics |
| expected_delivery_date | DATE | Promised delivery date | For on-time delivery tracking |
| actual_delivery_date | DATE | Date item delivered | NULL if not yet delivered |
| created_at | TIMESTAMP | Record creation time | UTC timestamp |

**Key Insight**: Track individual line items, not just orders (one order can have multiple items, partial shipments)

---

### 3. customers (Dimension Table)
**Purpose**: Customer master data  
**Row count**: 234K  
**Last updated**: Dec 15, 2026

| Column | Type | Description | Business Definition |
|---|---|---|---|
| customer_id | INT | Unique customer identifier | Primary key |
| customer_name | STRING | Customer full name | PII field (row-level security enabled) |
| email | STRING | Customer email | PII field (row-level security enabled) |
| customer_segment | STRING | Customer classification | Values: standard, premium, vip, wholesale |
| lifetime_value | DECIMAL(12,2) | Total spend ever | Useful for VIP/at-risk analysis |
| registration_date | DATE | Account creation date | For customer age/tenure analysis |
| country | STRING | Customer country | For regional analysis |
| is_active | BOOLEAN | Account active status | TRUE = customer has ordered in last 180 days |

**Key Insight**: Row-level security filters by region (some users can only see specific countries)

---

### 4. products (Dimension Table)
**Purpose**: Product catalog  
**Row count**: 45K  
**Last updated**: Dec 15, 2026

| Column | Type | Description | Business Definition |
|---|---|---|---|
| product_id | INT | Unique product identifier | Primary key |
| product_name | STRING | Product name | Customer-facing name |
| category | STRING | Product category | Values: electronics, clothing, home, sports, other |
| subcategory | STRING | Product subcategory | Finer granularity than category |
| unit_price | DECIMAL(10,2) | Current list price | May differ from historical prices in orders |
| is_active | BOOLEAN | Product availability | FALSE if discontinued/out of stock |
| fulfillment_sla_days | INT | Standard delivery SLA | Expected days to deliver (used for on-time calculation) |

**Key Insight**: `fulfillment_sla_days` varies by product (electronics might be 7 days, clothing 3 days)

---

## Genie Space Scope Decision

### What's IN (Why)
✅ **orders** — Core business fact  
✅ **fulfillment_items** — Line-level tracking (key for SLAs, returns)  
✅ **customers** — Dimension for segmentation/profiling  
✅ **products** — Dimension for category/SLA analysis  

### What's OUT (Why Not)
❌ **customer_addresses** — Over-scoped; fulfillment doesn't need address details  
❌ **payment_methods** — Not relevant to fulfillment analytics  
❌ **inventory_levels** — Separate domain (inventory management, not fulfillment)  
❌ **support_tickets** — Different domain (customer support, not fulfillment)  

**Principle**: Smaller, focused Genie Spaces give better answers. Over-scoping causes Genie to get confused.

---

## Sample Instructions for Genie (3 Required)

### Instruction 1: "On-Time Delivery"

**Common user ask**: "What percentage of orders were delivered on time?"

**Root cause of confusion**: Users might think:
- Definition A: Order shipped on time (from fulfillment_date)
- Definition B: Order arrived on time (from actual_delivery_date vs expected_delivery_date)

**Trusted SQL** (Genie learns this):
```sql
SELECT 
  CAST(SUM(CASE WHEN actual_delivery_date <= expected_delivery_date THEN 1 ELSE 0 END) AS FLOAT) 
  / COUNT(*) * 100 as on_time_pct
FROM fulfillment_items
WHERE actual_delivery_date IS NOT NULL
  AND fulfillment_status = 'delivered'
```

**Business rule encoded**: On-time = `actual_delivery_date <= expected_delivery_date` (considers SLA)

---

### Instruction 2: "Active Customers"

**Common user ask**: "How many active customers do we have?"

**Root cause of confusion**: Users might think:
- Definition A: Customers with an active account (is_active = TRUE)
- Definition B: Customers who ordered recently (last 90 days)
- Definition C: Customers who have ever ordered

**Trusted SQL** (Genie learns this):
```sql
SELECT COUNT(DISTINCT customer_id) as active_customer_count
FROM customers
WHERE is_active = TRUE
  AND customer_id IN (
    SELECT DISTINCT customer_id 
    FROM orders 
    WHERE order_date >= DATE_SUB(CURRENT_DATE(), 180)
  )
```

**Business rule encoded**: Active = `is_active=TRUE` AND ordered in last 180 days

---

### Instruction 3: "Fulfillment Speed by Product"

**Common user ask**: "Which products take longest to ship?"

**Root cause of confusion**: Users might confuse:
- Actual fulfillment time (order placed to shipped)
- SLA (promised time, varies by product)
- Delivery time (shipped to delivered)

**Trusted SQL** (Genie learns this):
```sql
SELECT 
  p.product_name,
  p.category,
  p.fulfillment_sla_days as promised_sla,
  CAST(DATEDIFF(fi.fulfillment_date, o.order_date) AS FLOAT) as avg_days_to_ship,
  COUNT(DISTINCT fi.fulfillment_id) as items_shipped
FROM fulfillment_items fi
JOIN orders o ON fi.order_id = o.order_id
JOIN products p ON fi.product_id = p.product_id
WHERE fi.fulfillment_status = 'shipped'
GROUP BY p.product_id, p.product_name, p.category, p.fulfillment_sla_days
ORDER BY avg_days_to_ship DESC
```

**Business rule encoded**: Compare actual ship time to promised SLA; group by product

---

## Genie Space Configuration Summary

### Metadata Quality Checklist
✅ **Table descriptions**: Clear purpose for each table  
✅ **Column descriptions**: Business meaning, not just data type  
✅ **Join relationships**: Explicitly documented (order_id, product_id, etc.)  
✅ **Sample instructions**: 3 high-impact queries teaching business logic  
✅ **Governance**: RLS enabled; PII fields identified  
✅ **Scope**: Intentionally curated (4 tables, not 20+)  

### Expected Genie Behavior
Once this space is configured:

**User asks**: "How many on-time deliveries did we have last month?"  
**Genie**: [Looks up "on-time delivery" instruction] [Knows to use actual_delivery_date vs expected_delivery_date] [Generates correct SQL]  
**Result**: Accurate answer, no analyst needed

**User asks**: "Who are our active VIP customers?"  
**Genie**: [Looks up "active customers" instruction] [Joins with customers.customer_segment] [Generates correct SQL]  
**Result**: Active customers filtered to segment='vip'

---

## Success Criteria for G1

✅ Genie Space created with 4 curated tables  
✅ Table/column descriptions comprehensive and business-focused  
✅ 3 sample instructions covering common terms (on-time, active, fulfillment speed)  
✅ Join relationships documented  
✅ Governance/RLS configured  
✅ Space is focused (not over-scoped)  

**Next steps** (G2-G5):
- G2: Deliberately break a question, diagnose, fix
- G3: Test with 2 user identities, verify RLS works
- G4: Call Genie API programmatically
- G5: Business handoff (vague ask → working demo)
