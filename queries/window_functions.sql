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
