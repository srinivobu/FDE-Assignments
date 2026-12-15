-- Test Query 2: Product Performance (has intentional issues)
-- A query that should trigger the SQL Query Validation SKILL

SELECT DISTINCT
    p.product_id,
    p.product_name,
    c.category_name,
    COUNT(*) as purchase_count,
    AVG(oi.quantity) as avg_quantity
FROM products p
JOIN categories c ON p.category_id = c.category_id
JOIN order_items oi ON p.product_id = oi.product_id
JOIN orders o ON oi.order_id = o.order_id
WHERE p.created_at > CURRENT_DATE - 365
    AND YEAR(o.created_at) = 2024
    AND oi.quantity > 0
GROUP BY p.product_id
ORDER BY purchase_count DESC;
