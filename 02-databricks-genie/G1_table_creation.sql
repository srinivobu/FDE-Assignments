-- G1: Genie Space Table Creation (Databricks SQL)
-- Order Fulfillment Analytics Space

-- ============================================================================
-- TABLE 1: orders (Fact Table)
-- ============================================================================

CREATE TABLE IF NOT EXISTS gold.order_fulfillment.orders (
  order_id INT NOT NULL,
  customer_id INT NOT NULL,
  order_date DATE NOT NULL,
  order_time TIMESTAMP NOT NULL,
  order_amount DECIMAL(12,2) NOT NULL,
  tax_amount DECIMAL(10,2) NOT NULL,
  shipping_cost DECIMAL(10,2) NOT NULL,
  order_status STRING NOT NULL COMMENT "Values: pending, confirmed, processing, shipped, delivered, cancelled, returned",
  channel STRING NOT NULL COMMENT "Sales channel: web, mobile, retail, wholesale",
  region STRING NOT NULL COMMENT "Fulfillment region: NA, EU, APAC, LATAM",
  created_at TIMESTAMP NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  PRIMARY KEY (order_id)
)
COMMENT "Core order records for order fulfillment analytics. One row per order."
PARTITIONED BY (order_date)
USING DELTA;

ALTER TABLE gold.order_fulfillment.orders
  SET TBLPROPERTIES (
    'delta.columnMapping.mode' = 'name',
    'comment' = 'Core order records. 2.8M rows as of Dec 15 2026.'
  );

-- Apply column-level descriptions
COMMENT ON COLUMN gold.order_fulfillment.orders.order_id IS "Unique order identifier; never null; primary key";
COMMENT ON COLUMN gold.order_fulfillment.orders.customer_id IS "Foreign key to customers table";
COMMENT ON COLUMN gold.order_fulfillment.orders.order_date IS "Date order was placed; partition column; use for filtering";
COMMENT ON COLUMN gold.order_fulfillment.orders.order_time IS "Exact timestamp for time-of-day analysis";
COMMENT ON COLUMN gold.order_fulfillment.orders.order_amount IS "Total order amount in USD; excludes tax and shipping";
COMMENT ON COLUMN gold.order_fulfillment.orders.tax_amount IS "Sales tax calculated at checkout";
COMMENT ON COLUMN gold.order_fulfillment.orders.shipping_cost IS "Shipping charge; 0 if free shipping applied";
COMMENT ON COLUMN gold.order_fulfillment.orders.order_status IS "Current order status; different from fulfillment_status";
COMMENT ON COLUMN gold.order_fulfillment.orders.channel IS "Sales channel: web, mobile, retail, wholesale";
COMMENT ON COLUMN gold.order_fulfillment.orders.region IS "Fulfillment region for RLS filtering";

-- ============================================================================
-- TABLE 2: fulfillment_items (Fact Table)
-- ============================================================================

CREATE TABLE IF NOT EXISTS gold.order_fulfillment.fulfillment_items (
  fulfillment_id INT NOT NULL,
  order_id INT NOT NULL,
  product_id INT NOT NULL,
  quantity_ordered INT NOT NULL,
  quantity_shipped INT NOT NULL COMMENT "Partial shipments possible",
  quantity_returned INT NOT NULL COMMENT "0 if not returned",
  unit_price DECIMAL(10,2) NOT NULL COMMENT "Historical price at order time",
  fulfillment_status STRING NOT NULL COMMENT "pending, allocated, packed, shipped, delivered, returned, cancelled",
  fulfillment_date DATE NOT NULL COMMENT "Date item was shipped; use for delivery SLA",
  fulfillment_time TIMESTAMP NOT NULL COMMENT "Exact ship timestamp",
  expected_delivery_date DATE NOT NULL COMMENT "Promised delivery date from SLA",
  actual_delivery_date DATE COMMENT "Date delivered; NULL if not yet delivered",
  created_at TIMESTAMP NOT NULL,
  PRIMARY KEY (fulfillment_id)
)
COMMENT "Line items in fulfillment tracking. One row per product per order. Tracks individual fulfillment status."
USING DELTA;

COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.fulfillment_id IS "Unique fulfillment identifier; primary key";
COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.order_id IS "Foreign key to orders table";
COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.product_id IS "Foreign key to products table";
COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.fulfillment_status IS "Line item status; independent of order_status";
COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.fulfillment_date IS "Critical for SLA tracking and delivery metrics";
COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.expected_delivery_date IS "Compare with actual_delivery_date to measure on-time performance";
COMMENT ON COLUMN gold.order_fulfillment.fulfillment_items.actual_delivery_date IS "NULL until item delivered; use in joins carefully";

-- ============================================================================
-- TABLE 3: customers (Dimension Table)
-- ============================================================================

CREATE TABLE IF NOT EXISTS gold.order_fulfillment.customers (
  customer_id INT NOT NULL,
  customer_name STRING NOT NULL COMMENT "PII - Row-level security enabled",
  email STRING NOT NULL COMMENT "PII - Row-level security enabled",
  customer_segment STRING NOT NULL COMMENT "standard, premium, vip, wholesale",
  lifetime_value DECIMAL(12,2) NOT NULL COMMENT "Total spend ever; for VIP/at-risk analysis",
  registration_date DATE NOT NULL COMMENT "Account creation; use for tenure analysis",
  country STRING NOT NULL COMMENT "For regional analysis and RLS filtering",
  is_active BOOLEAN NOT NULL COMMENT "TRUE = ordered in last 180 days",
  PRIMARY KEY (customer_id)
)
COMMENT "Customer master data. 234K rows as of Dec 15 2026. Row-level security enabled on PII fields."
USING DELTA;

COMMENT ON COLUMN gold.order_fulfillment.customers.customer_id IS "Unique customer identifier; primary key";
COMMENT ON COLUMN gold.order_fulfillment.customers.customer_name IS "PII field; subject to row-level security";
COMMENT ON COLUMN gold.order_fulfillment.customers.email IS "PII field; subject to row-level security";
COMMENT ON COLUMN gold.order_fulfillment.customers.customer_segment IS "Classification for segmentation: standard, premium, vip, wholesale";
COMMENT ON COLUMN gold.order_fulfillment.customers.is_active IS "TRUE if ordered in last 180 days; refresh daily";

-- ============================================================================
-- TABLE 4: products (Dimension Table)
-- ============================================================================

CREATE TABLE IF NOT EXISTS gold.order_fulfillment.products (
  product_id INT NOT NULL,
  product_name STRING NOT NULL COMMENT "Customer-facing name",
  category STRING NOT NULL COMMENT "electronics, clothing, home, sports, other",
  subcategory STRING NOT NULL COMMENT "Finer granularity than category",
  unit_price DECIMAL(10,2) NOT NULL COMMENT "Current list price (may differ from historical)",
  is_active BOOLEAN NOT NULL COMMENT "FALSE if discontinued",
  fulfillment_sla_days INT NOT NULL COMMENT "Standard delivery SLA (varies by product)",
  PRIMARY KEY (product_id)
)
COMMENT "Product catalog. 45K rows as of Dec 15 2026. Contains category and fulfillment SLA info."
USING DELTA;

COMMENT ON COLUMN gold.order_fulfillment.products.product_id IS "Unique product identifier; primary key";
COMMENT ON COLUMN gold.order_fulfillment.products.product_name IS "Customer-facing product name";
COMMENT ON COLUMN gold.order_fulfillment.products.fulfillment_sla_days IS "Critical for on-time delivery calculations; varies by product";
COMMENT ON COLUMN gold.order_fulfillment.products.is_active IS "FALSE for discontinued/out of stock products";

-- ============================================================================
-- CREATE VIEWS FOR COMMON QUERIES (Optional Genie hints)
-- ============================================================================

CREATE VIEW IF NOT EXISTS gold.order_fulfillment.v_on_time_deliveries AS
SELECT 
  fi.fulfillment_id,
  o.order_id,
  fi.fulfillment_date,
  fi.expected_delivery_date,
  fi.actual_delivery_date,
  CASE WHEN fi.actual_delivery_date <= fi.expected_delivery_date THEN TRUE ELSE FALSE END as is_on_time,
  DATEDIFF(fi.actual_delivery_date, fi.fulfillment_date) as days_in_transit
FROM gold.order_fulfillment.fulfillment_items fi
JOIN gold.order_fulfillment.orders o ON fi.order_id = o.order_id
WHERE fi.actual_delivery_date IS NOT NULL
  AND fi.fulfillment_status = 'delivered'
COMMENT "On-time delivery tracking: compares actual vs expected delivery dates";

CREATE VIEW IF NOT EXISTS gold.order_fulfillment.v_active_customers AS
SELECT 
  c.customer_id,
  c.customer_name,
  c.customer_segment,
  c.country,
  c.lifetime_value,
  COUNT(DISTINCT o.order_id) as order_count_180_days,
  MAX(o.order_date) as last_order_date
FROM gold.order_fulfillment.customers c
LEFT JOIN gold.order_fulfillment.orders o 
  ON c.customer_id = o.customer_id 
  AND o.order_date >= DATE_SUB(CURRENT_DATE(), 180)
WHERE c.is_active = TRUE
GROUP BY c.customer_id, c.customer_name, c.customer_segment, c.country, c.lifetime_value
COMMENT "Active customers: is_active=TRUE and ordered in last 180 days";

-- ============================================================================
-- GRANT PERMISSIONS (For Genie Space)
-- ============================================================================

-- Users can query this space (read-only for Genie)
GRANT SELECT ON TABLE gold.order_fulfillment.orders TO `order_fulfillment_readers`;
GRANT SELECT ON TABLE gold.order_fulfillment.fulfillment_items TO `order_fulfillment_readers`;
GRANT SELECT ON TABLE gold.order_fulfillment.customers TO `order_fulfillment_readers`;
GRANT SELECT ON TABLE gold.order_fulfillment.products TO `order_fulfillment_readers`;

-- PII masking/RLS rules would be configured separately in Unity Catalog
