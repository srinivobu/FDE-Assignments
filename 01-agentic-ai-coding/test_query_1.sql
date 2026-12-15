-- Test Query 1: User Order Summary
-- A query that should trigger the SQL Query Validation SKILL

SELECT 
    u.user_id,
    u.email,
    COUNT(o.order_id) as order_count,
    SUM(o.total_amount) as total_spent,
    MAX(o.created_at) as last_order_date
FROM users u
LEFT JOIN orders o ON u.user_id = o.user_id
WHERE u.created_at >= '2024-01-01'
    AND o.status = 'completed'
GROUP BY u.user_id, u.email
ORDER BY total_spent DESC
LIMIT 100;
