SELECT 'orders' AS table_name, COUNT(*) AS row_count FROM orders
UNION ALL
SELECT 'customers', COUNT(*) FROM customers
UNION ALL
SELECT 'sellers', COUNT(*) FROM sellers
UNION ALL
SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL
SELECT 'payments', COUNT(*) FROM payments
UNION ALL
SELECT 'reviews', COUNT(*) FROM reviews;

SELECT 'orders_missing_delivery' AS check_name, COUNT(*) AS row_count FROM orders WHERE order_delivered_customer_date IS NULL
UNION ALL
SELECT 'orders_missing_purchase', COUNT(*) FROM orders WHERE order_purchase_timestamp IS NULL;

SELECT MAX(price) AS max_price, MAX(freight_value) AS max_freight FROM order_items;
SELECT MIN(review_score) AS min_score, MAX(review_score) AS max_score, AVG(review_score) AS avg_score FROM reviews;
