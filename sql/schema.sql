-- ============================================================================
-- schema.sql
-- Star Schema cho Olist E-commerce Data Warehouse
-- Database: PostgreSQL
--
-- Cấu trúc: 1 Fact table trung tâm + nhiều Dimension table xung quanh
-- Fact table lưu các "sự kiện đo lường được" (giá, số lượng, review score...)
-- Dimension table lưu thông tin mô tả (ai, cái gì, ở đâu, khi nào)
-- ============================================================================

-- Xóa bảng cũ nếu tồn tại (dùng khi cần build lại từ đầu lúc dev/test)
DROP TABLE IF EXISTS fact_orders CASCADE;
DROP TABLE IF EXISTS dim_customer CASCADE;
DROP TABLE IF EXISTS dim_product CASCADE;
DROP TABLE IF EXISTS dim_seller CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_payment CASCADE;

-- ============================================================================
-- DIMENSION TABLES
-- Cột UNIQUE đã có sẵn index do Postgres tự tạo, nên không tạo thêm index cho mã gốc.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- dim_customer: thông tin khách hàng
-- Nguồn: olist_customers_dataset.csv
-- ----------------------------------------------------------------------------
CREATE TABLE dim_customer (
    customer_key            SERIAL PRIMARY KEY,        -- surrogate key (tự sinh)
    customer_id             VARCHAR(64) NOT NULL UNIQUE, -- natural key từ Olist
    customer_unique_id      VARCHAR(64),
    customer_zip_code_prefix VARCHAR(10),
    customer_city           VARCHAR(100),
    customer_state          VARCHAR(2)
);

-- ----------------------------------------------------------------------------
-- dim_product: thông tin sản phẩm
-- Nguồn: olist_products_dataset.csv + product_category_name_translation.csv
-- ----------------------------------------------------------------------------
CREATE TABLE dim_product (
    product_key             SERIAL PRIMARY KEY,
    product_id              VARCHAR(64) NOT NULL UNIQUE,
    product_category_name   VARCHAR(100),          -- tên gốc tiếng Bồ Đào Nha
    product_category_name_en VARCHAR(100),         -- tên đã dịch sang tiếng Anh
    product_weight_g        NUMERIC,
    product_length_cm       NUMERIC,
    product_height_cm       NUMERIC,
    product_width_cm        NUMERIC
);

CREATE INDEX idx_dim_product_category ON dim_product(product_category_name_en);

-- ----------------------------------------------------------------------------
-- dim_seller: thông tin người bán
-- Nguồn: olist_sellers_dataset.csv
-- ----------------------------------------------------------------------------
CREATE TABLE dim_seller (
    seller_key              SERIAL PRIMARY KEY,
    seller_id               VARCHAR(64) NOT NULL UNIQUE,
    seller_zip_code_prefix  VARCHAR(10),
    seller_city             VARCHAR(100),
    seller_state            VARCHAR(2)
);

-- ----------------------------------------------------------------------------
-- dim_payment: phương thức thanh toán
-- Nguồn: olist_order_payments_dataset.csv
-- Vì 1 order có thể có nhiều payment record (trả góp nhiều lần),
-- bảng này lưu ở granularity "1 dòng = 1 lần thanh toán"
-- ----------------------------------------------------------------------------
CREATE TABLE dim_payment (
    payment_key             SERIAL PRIMARY KEY,
    order_id                VARCHAR(64) NOT NULL,
    payment_sequential      INT,
    payment_type            VARCHAR(50),       -- credit_card, boleto, voucher...
    payment_installments    INT,               -- số kỳ trả góp
    payment_value           NUMERIC(12,2)
);

CREATE INDEX idx_dim_payment_order_id ON dim_payment(order_id);

-- ----------------------------------------------------------------------------
-- dim_date: bảng ngày tháng, hỗ trợ phân tích theo thời gian
-- Được generate sẵn (không lấy từ Olist), phủ khoảng thời gian dataset có dữ liệu
-- ----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_key                INT PRIMARY KEY,        -- format: YYYYMMDD, VD 20180115
    full_date               DATE NOT NULL UNIQUE,
    day                     INT,
    month                   INT,
    month_name              VARCHAR(20),
    quarter                 INT,
    year                    INT,
    day_of_week             INT,                     -- 0 = Thứ 2, ..., 6 = Chủ nhật
    day_name                VARCHAR(20),
    is_weekend              BOOLEAN
);

-- ============================================================================
-- FACT TABLE
-- ============================================================================

-- ----------------------------------------------------------------------------
-- fact_orders: bảng trung tâm, mỗi dòng = 1 sản phẩm trong 1 đơn hàng
-- Granularity: order_item level (join order_items + orders + reviews)
-- Nguồn: olist_orders_dataset.csv + olist_order_items_dataset.csv
--        + olist_order_reviews_dataset.csv
-- ----------------------------------------------------------------------------
CREATE TABLE fact_orders (
    order_item_key          SERIAL PRIMARY KEY,

    -- Natural keys (giữ lại để dễ trace / debug)
    order_id                VARCHAR(64) NOT NULL,
    order_item_id           INT NOT NULL,

    -- Foreign keys tới các dimension
    customer_key            INT REFERENCES dim_customer(customer_key),
    product_key             INT REFERENCES dim_product(product_key),
    seller_key              INT REFERENCES dim_seller(seller_key),
    order_date_key          INT REFERENCES dim_date(date_key),
    delivered_date_key      INT REFERENCES dim_date(date_key),

    -- Measures (các con số cần đo lường/phân tích)
    price                   NUMERIC(12,2),      -- giá sản phẩm
    freight_value           NUMERIC(12,2),      -- phí vận chuyển
    review_score            SMALLINT,           -- điểm đánh giá (1-5), NULL nếu chưa có review

    -- Trạng thái đơn hàng (giữ nguyên từ nguồn để lọc/phân tích)
    order_status            VARCHAR(30),        -- delivered, shipped, canceled...

    -- Timestamp gốc (giữ lại full timestamp bên cạnh date_key để tính khoảng thời gian giao hàng)
    order_purchase_timestamp       TIMESTAMP,
    order_delivered_customer_date  TIMESTAMP,
    order_estimated_delivery_date  TIMESTAMP,

    -- Metadata
    loaded_at               TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Một dòng = một sản phẩm trong đơn. Join nhầm làm nhân dòng thì lần nạp sẽ lỗi, không âm thầm sai.
    UNIQUE (order_id, order_item_id)
);

-- Index của UNIQUE ở trên bắt đầu bằng order_id nên tìm theo order_id cũng dùng được.
CREATE INDEX idx_fact_orders_customer_key ON fact_orders(customer_key);
CREATE INDEX idx_fact_orders_product_key ON fact_orders(product_key);
CREATE INDEX idx_fact_orders_seller_key ON fact_orders(seller_key);
CREATE INDEX idx_fact_orders_order_date_key ON fact_orders(order_date_key);
-- Đo trong benchmarks/indexes.py: nhanh khi lọc ít ngày, vô ích khi lọc cả năm.
CREATE INDEX idx_fact_orders_delivered_date_key ON fact_orders(delivered_date_key);

-- ============================================================================
-- GHI CHÚ THIẾT KẾ (không phải code, chỉ để tham khảo khi làm README/báo cáo)
-- ============================================================================
-- 1. Vì sao chọn Star Schema thay vì Snowflake Schema?
--    - Star Schema denormalize dimension → query đơn giản hơn, join ít hơn,
--      phù hợp cho mục đích phân tích (OLAP) hơn là giao dịch (OLTP).
--
-- 2. Vì sao dùng surrogate key (SERIAL) thay vì dùng thẳng natural key (VARCHAR)?
--    - Join trên INT nhanh hơn join trên VARCHAR (hiệu năng tốt hơn)
--    - Cô lập warehouse khỏi thay đổi ở hệ thống nguồn (nếu customer_id đổi
--      format, warehouse vẫn ổn định nhờ surrogate key)
--
-- 3. dim_payment không join trực tiếp 1-1 vào fact_orders vì 1 order có thể
--    có nhiều payment (trả góp) trong khi fact_orders ở granularity order_item.
--    => Giữ dim_payment là bảng riêng, join qua order_id khi cần phân tích. Phải gộp
--       payment theo order_id trước khi join, nếu không tiền sẽ bị nhân theo số sản phẩm.
--
-- 4. dim_date được generate bằng script Python (xem etl/transform.py),
--    không lấy trực tiếp từ Olist vì Olist không có bảng ngày tháng riêng.
-- ============================================================================