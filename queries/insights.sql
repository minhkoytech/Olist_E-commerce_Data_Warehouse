-- Các truy vấn tạo ra số liệu ở mục "Kết quả" trong README.
--   docker compose exec warehouse-db psql -U admin -d olist_warehouse -f queries/insights.sql
--
-- fact_orders có 1 dòng cho mỗi sản phẩm trong đơn, nên khi đếm đơn hàng phải dùng
-- COUNT(DISTINCT order_id) hoặc gộp về 1 dòng mỗi đơn trước.

\echo '1. Quy mô dữ liệu'
SELECT COUNT(*)                            AS order_items,
       COUNT(DISTINCT f.order_id)          AS orders,
       COUNT(DISTINCT c.customer_unique_id) AS customers,
       ROUND(SUM(f.price))                 AS product_revenue_brl,
       MIN(f.order_purchase_timestamp)::date AS first_order,
       MAX(f.order_purchase_timestamp)::date AS last_order
FROM fact_orders f
JOIN dim_customer c USING (customer_key);

\echo '2. Giao trễ ảnh hưởng thế nào tới điểm đánh giá (mỗi đơn tính 1 lần)'
WITH orders AS (
    SELECT order_id,
           MAX(review_score) AS review_score,
           BOOL_OR(order_delivered_customer_date::date > order_estimated_delivery_date::date) AS is_late
    FROM fact_orders
    WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
    GROUP BY order_id
)
SELECT CASE WHEN is_late THEN 'late' ELSE 'on time' END AS delivery,
       COUNT(*)                                          AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_orders,
       ROUND(AVG(review_score), 2)                       AS avg_review,
       ROUND(100.0 * COUNT(*) FILTER (WHERE review_score = 1) / COUNT(review_score), 1) AS pct_one_star
FROM orders
GROUP BY is_late
ORDER BY is_late;

\echo '3. Ba tháng có doanh thu cao nhất, so với tháng liền trước'
WITH monthly AS (
    SELECT d.year, d.month, SUM(f.price) AS revenue
    FROM fact_orders f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year, d.month
)
SELECT year, month, ROUND(revenue) AS revenue_brl,
       ROUND(100.0 * (revenue / LAG(revenue) OVER (ORDER BY year, month) - 1), 1) AS pct_vs_previous_month
FROM monthly
ORDER BY revenue DESC
LIMIT 3;

\echo '4. Năm nhóm hàng có doanh thu cao nhất'
SELECT p.product_category_name_en AS category,
       COUNT(*)                   AS items,
       ROUND(SUM(f.price))        AS revenue_brl,
       ROUND(100.0 * SUM(f.price) / SUM(SUM(f.price)) OVER (), 1) AS pct_revenue
FROM fact_orders f
JOIN dim_product p USING (product_key)
GROUP BY 1
ORDER BY revenue_brl DESC
LIMIT 5;

\echo '5. Doanh thu phụ thuộc bao nhiêu vào nhóm người bán lớn nhất'
WITH sellers AS (
    SELECT seller_key, SUM(price) AS revenue,
           NTILE(10) OVER (ORDER BY SUM(price) DESC) AS decile
    FROM fact_orders
    GROUP BY seller_key
)
SELECT COUNT(*) FILTER (WHERE decile = 1) AS top_10pct_sellers,
       ROUND(100.0 * SUM(revenue) FILTER (WHERE decile = 1) / SUM(revenue), 1) AS pct_revenue
FROM sellers;

\echo '6. Thời gian giao trung bình: São Paulo so với các bang khác (mỗi đơn tính 1 lần)'
WITH orders AS (
    SELECT DISTINCT f.order_id, c.customer_state,
           EXTRACT(EPOCH FROM f.order_delivered_customer_date - f.order_purchase_timestamp) / 86400 AS days
    FROM fact_orders f
    JOIN dim_customer c USING (customer_key)
    WHERE f.order_status = 'delivered' AND f.order_delivered_customer_date IS NOT NULL
)
SELECT CASE WHEN customer_state = 'SP' THEN 'SP' ELSE 'other states' END AS customers_in,
       COUNT(*) AS orders, ROUND(AVG(days)::numeric, 1) AS avg_days
FROM orders
GROUP BY 1
ORDER BY 3;
