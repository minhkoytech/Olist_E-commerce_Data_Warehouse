-- Các truy vấn dùng window function.
--   docker compose exec warehouse-db psql -U admin -d olist_warehouse -f queries/window_functions.sql
--
-- Window function tính trên nhiều dòng nhưng không gộp chúng lại như GROUP BY.

\echo '1. Ba người bán có doanh thu cao nhất ở mỗi bang (năm bang bán nhiều nhất)'
WITH sellers AS (
    SELECT s.seller_state, s.seller_id, SUM(f.price) AS revenue
    FROM fact_orders f
    JOIN dim_seller s USING (seller_key)
    GROUP BY s.seller_state, s.seller_id
),
ranked AS (
    SELECT *,
           -- RANK để hai người bằng doanh thu có cùng hạng. ROW_NUMBER sẽ bỏ một người tùy ý.
           RANK() OVER (PARTITION BY seller_state ORDER BY revenue DESC) AS place,
           SUM(revenue) OVER (PARTITION BY seller_state)                AS state_revenue
    FROM sellers
),
states AS (
    SELECT seller_state FROM sellers GROUP BY seller_state ORDER BY SUM(revenue) DESC LIMIT 5
)
SELECT seller_state, place, LEFT(seller_id, 8) AS seller, ROUND(revenue) AS revenue_brl,
       ROUND(100 * revenue / state_revenue, 1) AS pct_of_state
FROM ranked
JOIN states USING (seller_state)
WHERE place <= 3
ORDER BY state_revenue DESC, place, seller;

\echo '2. Khách mua lại sau bao lâu'
WITH orders AS (
    -- fact_orders có 1 dòng mỗi sản phẩm: gộp về 1 dòng mỗi đơn, nếu không hai món trong một đơn
    -- sẽ thành hai lần mua cách nhau 0 ngày. customer_id đổi theo từng đơn nên phải dùng unique_id.
    SELECT DISTINCT c.customer_unique_id, f.order_id, f.order_purchase_timestamp AS bought_at
    FROM fact_orders f
    JOIN dim_customer c USING (customer_key)
),
gaps AS (
    SELECT customer_unique_id,
           bought_at - LAG(bought_at) OVER (PARTITION BY customer_unique_id ORDER BY bought_at, order_id) AS gap
    FROM orders
)
SELECT COUNT(DISTINCT customer_unique_id)                            AS customers,
       COUNT(DISTINCT customer_unique_id) FILTER (WHERE gap IS NOT NULL) AS bought_again,
       ROUND(100.0 * COUNT(DISTINCT customer_unique_id) FILTER (WHERE gap IS NOT NULL)
             / COUNT(DISTINCT customer_unique_id), 1)                AS pct_bought_again,
       ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM gap)) / 86400)::numeric, 1)
                                                                     AS median_days_between,
       ROUND(100.0 * COUNT(*) FILTER (WHERE gap < INTERVAL '1 day') / COUNT(gap), 1) AS pct_within_a_day
FROM gaps;

\echo '3. Doanh thu cộng dồn từ đầu năm và trung bình 3 tháng gần nhất'
WITH monthly AS (
    SELECT d.year, d.month, SUM(f.price) AS revenue
    FROM fact_orders f
    JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year, d.month
)
SELECT year, month, ROUND(revenue) AS revenue_brl,
       ROUND(SUM(revenue) OVER (PARTITION BY year ORDER BY month)) AS year_to_date,
       -- ROWS đếm dòng, không đếm tháng: tháng nào không có đơn thì không có dòng.
       ROUND(AVG(revenue) OVER (ORDER BY year, month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)) AS avg_3_rows
FROM monthly
ORDER BY year, month;
